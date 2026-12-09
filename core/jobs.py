"""Background workers: one thread runs scraping/enrichment jobs one at a time,
another ticks the email sequencer and inbox checker."""
import json
import re
import threading
import time
import traceback
from datetime import datetime, timedelta

from . import db, emailer, leads, scoring
from .utils import canonical_country, find_country, is_place_name, locate, looks_indian

_lock = threading.Lock()
_started = False


class JobCtx:
    def __init__(self, job_id):
        self.id = job_id
        self.added_ids = []
        self.new_ids = []      # only leads that were not in the list before
        self.note = ""         # extra line for the finished message
        self.counts = {"found": 0, "added": 0, "merged": 0}
        self.area = None       # {"states": {...}, "countries": {...}}: keep only businesses located there
        self.outside = []      # businesses dropped because they are outside the chosen area
        self.skipped = 0       # results not opened: another trade, or already in the list but outside the area
        self._last_flush = 0

    def log(self, msg):
        line = f"[{datetime.now().strftime('%H:%M:%S')}] {msg}"
        print(f"job {self.id}: {msg}")
        j = db.q("SELECT log FROM jobs WHERE id=?", (self.id,), one=True)
        lines = (j["log"] or "").split("\n") if j else []
        lines = (lines + [line])[-500:]
        db.update("jobs", self.id, {"log": "\n".join(lines).strip()})

    def set_status(self, status, message=None):
        d = {"status": status}
        if message is not None:
            d["message"] = message
        cur = db.q("SELECT status FROM jobs WHERE id=?", (self.id,), one=True)
        if cur and cur["status"] == "cancelled":
            return
        db.update("jobs", self.id, d)

    def outside_area(self, raw):
        """The place a business is in, when that is outside the states / countries this search was asked for."""
        if not self.area:
            return None
        addr = raw.get("address") or ""
        country = "India" if looks_indian(addr) else (canonical_country(raw.get("country")) or find_country(addr) or "India")
        if country not in self.area["countries"]:
            return country
        if country == "India" and self.area["states"]:
            st, city = locate(addr)
            if st and st not in self.area["states"]:
                return f"{city}, {st}" if city else st
        return None

    def known_place(self, url, max_age_days=120):
        """Lead id if this Google Maps place is already in the list (seen in the last max_age_days), else None."""
        key = place_key(url)
        if not key:
            return None
        r = db.q("SELECT lead_id, at FROM seen_places WHERE place=?", (key,), one=True)
        if not r or not db.q("SELECT 1 FROM leads WHERE id=?", (r["lead_id"],), one=True):
            return None
        if r["at"] and r["at"] < (datetime.now() - timedelta(days=max_age_days)).strftime("%Y-%m-%d %H:%M:%S"):
            return None        # old: open it again to refresh phone / rating
        return r["lead_id"]

    def found_again(self, lead_id):
        """A place we skipped because it is already in the list: count it and tie it to this search session."""
        if self.area and self.area["states"]:
            r = db.q("SELECT state, country FROM leads WHERE id=?", (lead_id,), one=True)
            if r and (r["country"] or "India") == "India" and r["state"] and r["state"] not in self.area["states"]:
                self.skipped += 1
                return             # already in your list, but outside this search's area: not part of it
        self.counts["found"] += 1
        self.counts["merged"] += 1
        db.x("INSERT OR IGNORE INTO lead_jobs(lead_id, job_id, how, at) VALUES(?,?,?,?)",
             (lead_id, self.id, "again", db.now()))
        db.update("jobs", self.id, dict(self.counts))

    def cancelled(self):
        j = db.q("SELECT status FROM jobs WHERE id=?", (self.id,), one=True)
        return not j or j["status"] == "cancelled"

    def progress(self, i, total, message=None):
        d = {"progress": i, "total": total}
        if message:
            d["message"] = message
        db.update("jobs", self.id, d)

    def emit(self, raw):
        if not raw or not raw.get("name"):
            return
        src = raw.pop("_source", None) or "scrape"
        if is_place_name(raw.get("name")) and not (raw.get("phones") or raw.get("phone")) and not raw.get("category"):
            self.log(f"  ↷ left out “{raw.get('name')}” (a town's page, not a business)")
            return
        out = self.outside_area(raw)
        if out:
            self.outside.append(f"{raw.get('name')} ({out})")
            return
        self.counts["found"] += 1
        lid, how = leads.upsert(raw, src)
        key = place_key(raw.get("source_url")) if src == "google_maps" else None
        if lid and key:
            db.x("INSERT OR REPLACE INTO seen_places(place, lead_id, at) VALUES(?,?,?)", (key, lid, db.now()))
        if lid and how in ("added", "merged"):
            if how == "added":
                db.x("UPDATE leads SET first_job_id=? WHERE id=? AND first_job_id IS NULL", (self.id, lid))
            db.x("INSERT OR IGNORE INTO lead_jobs(lead_id, job_id, how, at) VALUES(?,?,?,?)",
                 (lid, self.id, "new" if how == "added" else "again", db.now()))
        if how == "added":
            self.counts["added"] += 1
            self.added_ids.append(lid)
            self.new_ids.append(lid)
        elif how == "merged":
            self.counts["merged"] += 1
            if lid not in self.added_ids:
                self.added_ids.append(lid)
        db.update("jobs", self.id, dict(self.counts))


def place_key(url):
    """Google's own id for a Maps place (…!1s0x390d…:0x8f2…), or the place path as a fallback."""
    if not url or "/maps/place/" not in url:
        return None
    m = re.search(r"!1s(0x[0-9a-f]+:0x[0-9a-f]+)", url)
    if m:
        return m.group(1)
    m = re.search(r"/maps/place/([^/?]+)", url)
    return ("p:" + m.group(1).lower()) if m else None


def create_job(type_, params):
    return db.insert("jobs", {"type": type_, "params": json.dumps(params), "status": "queued", "created_at": db.now(),
                              "log": ""})


# ------------------------------------------------------------------ job types
def _city_row(label, country):
    return db.q("SELECT * FROM cities WHERE name=? AND country=? LIMIT 1", (label, country), one=True) or \
        db.q("SELECT * FROM cities WHERE name=? ORDER BY country='India' DESC LIMIT 1", (label,), one=True) or {}


def _places(p):
    """Search places from job params: [{"label","city","country"}]; older jobs sent plain city names.
    Each place is completed from the cities table with its state (region) and tier."""
    places = []
    for c in p.get("places") or []:
        if isinstance(c, dict) and (c.get("label") or c.get("city")):
            label = c.get("label") or c.get("city")
            country = c.get("country") or "India"
            row = _city_row(label, country)
            places.append({"label": label, "city": c.get("city") or row.get("city") or label, "country": country,
                           "region": c.get("region") or row.get("region") or "", "tier": int(row.get("tier") or c.get("tier") or 2)})
    for c in p.get("cities") or []:
        if isinstance(c, str) and c.strip():
            row = _city_row(c.strip(), p.get("country") or "India")
            places.append({"label": c.strip(), "city": row.get("city") or c.strip(),
                           "country": row.get("country") or p.get("country") or "India",
                           "region": row.get("region") or "", "tier": int(row.get("tier") or 2)})
    return places or [{"label": "", "city": None, "country": p.get("country") or "India", "region": "", "tier": 1}]


def _ambiguous_in_india(city):
    try:
        from core.utils import _city_states
        return len(_city_states.get(city) or ()) > 1
    except Exception:
        return False


def _place_text(pl):
    """What is typed after 'in' on Google Maps. Small Indian towns get their state added ('Lalganj, Bihar') because
    many town names exist in several states; big cities stay as they are (so earlier searches are still recognised)."""
    if not pl["label"]:
        return ""
    if pl["country"] == "India":
        region = pl.get("region") or ""
        if region and "," not in pl["label"] and region.lower() != pl["label"].lower() \
                and (pl.get("tier", 2) >= 3 or _ambiguous_in_india(pl.get("city") or pl["label"])):
            return f"{pl['label']}, {region}"
        return pl["label"]
    if pl["country"].lower() in pl["label"].lower():
        return pl["label"]
    return f"{pl['label']}, {pl['country']}"


def _ordered(sources, keywords, places):
    """Search order for big runs: biggest cities first with every keyword (most valuable keywords first), then the
    next tier of cities, and so on — so a long state-wide run delivers the best leads first."""
    prio = {r["keyword"]: r["priority"] for r in db.q("SELECT keyword, priority FROM keywords")}
    kws = sorted(enumerate(keywords), key=lambda x: (prio.get(x[1].lower(), 2), x[0]))
    pls = sorted(enumerate(places), key=lambda x: (x[1].get("tier", 2), x[0]))
    tiers = sorted({pl.get("tier", 2) for _, pl in pls})
    out = []
    for t in tiers:
        for s in sources:
            for _, k in kws:
                for _, pl in pls:
                    if pl.get("tier", 2) == t:
                        out.append((s, k, pl))
    return out


def run_scrape(ctx, p):
    from scrapers.browser import Browser, BrowserUnavailable
    from scrapers.sources import SOURCES, _to_lead
    from scrapers.enrich import enrich_lead
    from scrapers.crosscheck import crosscheck_lead, pick_for_crosscheck

    sources = [s for s in p.get("sources", []) if s in SOURCES]
    keywords = [k for k in p.get("keywords", []) if k.strip()]
    places = _places(p)
    limit = max(5, min(200, int(p.get("limit") or 40)))
    skip_days = int(p.get("skip_recent_days", 30))
    combos = _ordered(sources, keywords, places)
    # Keep only businesses inside the chosen states (Google also shows nearby places across the border)
    india = [pl for pl in places if pl["country"] == "India"]
    if places and all(pl.get("region") for pl in india):
        ctx.area = {"states": {pl["region"] for pl in india}, "countries": {pl["country"] for pl in places}}
        if india:
            ctx.log("Only businesses located in " + ", ".join(sorted(ctx.area["states"])) + " are kept.")
    ctx.log(f"Plan: {len(sources)} source(s) × {len(keywords)} keyword(s) × {len(places)} place(s) = {len(combos)} searches")
    # "Keep going until good leads run out": biggest places first (combos are already in that order);
    # stop once `streak` searches in a row bring no new lead of a good grade, and drop a keyword that
    # found nothing good in its first `kw_towns` places.
    dry = p.get("until_dry") or None
    if dry:
        good = set(dry.get("grades") or ["A", "B", "C"])
        max_streak = max(5, int(dry.get("streak") or 25))
        kw_towns = max(3, int(dry.get("kw_towns") or 8))
        streak, kw_stat, dropped = 0, {}, set()
        ctx.log(f"Mode: keep going until good leads run out — stops after {max_streak} searches in a row with no new "
                f"{'/'.join(sorted(good))} lead; a keyword with nothing good in {kw_towns} places is dropped")
    try:
        with Browser(ctx) as b:
            for i, (s, k, pl) in enumerate(combos, 1):
                if ctx.cancelled():
                    ctx.log("Cancelled.")
                    return
                c = _place_text(pl)
                if pl["country"] != "India" and s in ("indiamart", "tradeindia", "justdial"):
                    continue  # Indian directories only make sense for Indian cities
                ctx.progress(i - 1, len(combos), f"{SOURCES[s].label}: “{k}” {('in ' + c) if c else ''}")
                if skip_days:
                    done = db.q("SELECT ran_at FROM searches_done WHERE source=? AND keyword=? AND city=?", (s, k, c), one=True)
                    if done and done["ran_at"] > (datetime.now() - timedelta(days=skip_days)).strftime("%Y-%m-%d %H:%M:%S"):
                        ctx.log(f"↷ skip {SOURCES[s].label} “{k}” {c} (already searched on {done['ran_at'][:10]})")
                        continue
                if dry and k in dropped:
                    continue
                ctx.log(f"→ {SOURCES[s].label}: “{k}” {('in ' + c) if c else ''}")
                b.place = {"label": c, "city": pl["city"], "country": pl["country"], "state": pl.get("region") if pl["country"] == "India" else None}
                before, out0, sk0 = ctx.counts["found"], len(ctx.outside), ctx.skipped
                n0, failed = len(ctx.new_ids), False
                try:
                    recs = SOURCES[s].search(b, k, c, limit) or []
                    for r in recs:
                        ctx.emit(_to_lead(r, s, k, *b.hint(c)) if "_source" not in r else r)
                except Exception as e:
                    failed = True
                    ctx.log(f"  ! error: {str(e).splitlines()[0][:200]}")
                got = ctx.counts["found"] - before
                gone = ctx.outside[out0:]
                ctx.log(f"  {got} result(s) · total added {ctx.counts['added']}, merged {ctx.counts['merged']}"
                        + (f" · left out {len(gone)} outside the chosen area: " + "; ".join(gone[:5])
                           + ("…" if len(gone) > 5 else "") if gone else ""))
                got += len(gone) + ctx.skipped - sk0   # the search did run: remember it even if nothing was kept
                if dry and not failed:
                    new = ctx.new_ids[n0:]
                    g = sum(1 for r in db.q(f"SELECT grade FROM leads WHERE id IN ({','.join('?' * len(new))})", new)
                            if r["grade"] in good) if new else 0
                    streak = 0 if g else streak + 1
                    st = kw_stat.setdefault(k, [0, 0]); st[0] += 1; st[1] += g
                    ctx.log(f"  {g} new good lead(s) · {streak} search(es) in a row without one")
                    if st[0] >= kw_towns and st[1] == 0 and k not in dropped:
                        dropped.add(k)
                        ctx.log(f"  ✂ dropping “{k}”: nothing good in {st[0]} places")
                    if streak >= max_streak or len(dropped) == len(keywords):
                        ctx.note = (f"good leads ran out ({streak} searches in a row found no new "
                                    f"{'/'.join(sorted(good))} lead)") if streak >= max_streak else "every keyword stopped finding good leads"
                        ctx.log("■ Stopping: " + ctx.note)
                        if got:
                            db.x("INSERT OR REPLACE INTO searches_done(source,keyword,city,ran_at,results) VALUES(?,?,?,?,?)",
                                 (s, k, c, db.now(), got))
                        break
                if got:  # only remember searches that actually returned results (failed ones are retried next time)
                    db.x("INSERT OR REPLACE INTO searches_done(source,keyword,city,ran_at,results) VALUES(?,?,?,?,?)",
                         (s, k, c, db.now(), got))
                db.x("UPDATE keywords SET last_run_at=? WHERE keyword=?", (db.now(), k))
                b.pause()
            ctx.progress(len(combos), len(combos))
            b.place = {}
            if p.get("enrich", True) and ctx.added_ids and not ctx.cancelled():
                todo = [r["id"] for r in db.q(
                    f"SELECT id FROM leads WHERE id IN ({','.join('?' * len(ctx.added_ids))}) AND enriched_at IS NULL",
                    ctx.added_ids)]
                ctx.log(f"Enriching {len(todo)} lead(s) from their websites…")
                for j, lid in enumerate(todo, 1):
                    if ctx.cancelled():
                        return
                    ctx.progress(j, len(todo), "Enriching from websites")
                    try:
                        enrich_lead(lid, b, ctx.log)
                    except Exception as e:
                        ctx.log(f"  ! enrich error: {e}")
            cc = p.get("crosscheck")
            if cc and ctx.added_ids and not ctx.cancelled():
                cfg = {**(db.get_setting("scraper", {}) or {}), **cc}
                todo = pick_for_crosscheck(ctx.added_ids, cfg)
                if todo:
                    ctx.log(f"Cross-checking the best {len(todo)} lead(s) on Indian B2B directories…")
                for j, (lid, sites) in enumerate(todo, 1):
                    if ctx.cancelled():
                        return
                    ctx.progress(j, len(todo), "Cross-checking on IndiaMART / JustDial")
                    try:
                        crosscheck_lead(lid, b, sites, ctx.log)
                    except Exception as e:
                        ctx.log(f"  ! cross-check error: {str(e).splitlines()[0][:200]}")
    except BrowserUnavailable as e:
        ctx.log(str(e))
        raise


def run_crosscheck(ctx, p):
    from scrapers.browser import Browser
    from scrapers.crosscheck import crosscheck_lead, pick_for_crosscheck
    cfg = {**(db.get_setting("scraper", {}) or {}), **(p.get("options") or {}), "crosscheck_max": 10 ** 6}
    ids = [int(i) for i in p.get("ids") or []]
    rows = db.q(f"SELECT id FROM leads WHERE id IN ({','.join('?' * len(ids)) or '0'})", ids)
    for r in rows:  # a manual cross-check re-checks leads checked before
        db.x("UPDATE leads SET crosschecked_at=NULL WHERE id=?", (r["id"],))
    todo = pick_for_crosscheck([r["id"] for r in rows], cfg)
    skipped = len(rows) - len(todo)
    ctx.log(f"Cross-checking {len(todo)} lead(s)" + (f" ({skipped} skipped: outside India or segment not B2B)" if skipped else ""))
    with Browser(ctx) as b:
        for j, (lid, sites) in enumerate(todo, 1):
            if ctx.cancelled():
                return
            ctx.progress(j, len(todo), "Cross-checking on IndiaMART / JustDial")
            try:
                crosscheck_lead(lid, b, sites, ctx.log)
            except Exception as e:
                ctx.log(f"  ! cross-check error: {str(e).splitlines()[0][:200]}")


def run_enrich(ctx, p):
    from scrapers.enrich import enrich_lead
    ids = p.get("ids") or [r["id"] for r in db.q("SELECT id FROM leads WHERE enriched_at IS NULL AND do_not_contact=0 ORDER BY score DESC LIMIT 500")]
    ctx.log(f"Enriching {len(ids)} lead(s)…")
    browser = None
    try:
        for i, lid in enumerate(ids, 1):
            if ctx.cancelled():
                return
            ctx.progress(i, len(ids), "Visiting websites")
            try:
                enrich_lead(lid, browser, ctx.log)
            except Exception as e:
                ctx.log(f"  ! {lid}: {e}")
            time.sleep(0.5)
    finally:
        pass


def run_rescore(ctx, p):
    n = scoring.rescore_all()
    ctx.log(f"Rescored {n} lead(s).")


def run_browsertest(ctx, p):
    """Opens the browser LeadDesk will use for searches and loads Google Maps once, to catch setup problems early."""
    from scrapers.browser import Browser, BrowserUnavailable
    try:
        with Browser(ctx) as b:
            ctx.log(f"Browser started ({'hidden' if b.headless else 'visible window'}). Opening Google Maps…")
            ok = b.goto("https://www.google.com/maps?hl=en")
            title = b.page.title() if ok else ""
            if ok:
                ctx.log(f"✓ Google Maps opened (“{title[:60]}”). Lead searches will work.")
            else:
                ctx.log("! The browser started but Google Maps did not load. Check your internet connection.")
            db.set_setting("browser_test", {"ok": bool(ok), "at": db.now()})
            b.pause(2, 3)
    except BrowserUnavailable as e:
        db.set_setting("browser_test", {"ok": False, "at": db.now(), "error": str(e)})
        ctx.log("! " + str(e))
        raise


RUNNERS = {"scrape": run_scrape, "enrich": run_enrich, "rescore": run_rescore, "crosscheck": run_crosscheck, "browsertest": run_browsertest}


def _job_loop():
    db.x("UPDATE jobs SET status='error', message='Interrupted (app was closed)', finished_at=coalesce(finished_at, ?) "
         "WHERE status IN ('running','paused')", (db.now(),))
    while True:
        try:
            j = db.q("SELECT * FROM jobs WHERE status='queued' ORDER BY id LIMIT 1", one=True)
            if not j:
                time.sleep(1.5)
                continue
            ctx = JobCtx(j["id"])
            db.update("jobs", j["id"], {"status": "running", "started_at": db.now()})
            try:
                RUNNERS[j["type"]](ctx, json.loads(j["params"] or "{}"))
                if not ctx.cancelled():
                    db.update("jobs", j["id"], {"status": "done", "finished_at": db.now(),
                                                "message": f"Done · {ctx.counts['added']} new, {ctx.counts['merged']} merged"
                                                           + (f" · {ctx.note}" if ctx.note else "")})
            except Exception as e:
                ctx.log("ERROR: " + str(e))
                traceback.print_exc()
                db.update("jobs", j["id"], {"status": "error", "message": str(e)[:300], "finished_at": db.now()})
        except Exception:
            traceback.print_exc()
            time.sleep(3)


def _email_loop():
    while True:
        try:
            emailer.tick()
        except Exception:
            traceback.print_exc()
        time.sleep(20)


def start():
    global _started
    with _lock:
        if _started:
            return
        _started = True
        threading.Thread(target=_job_loop, daemon=True, name="jobs").start()
        threading.Thread(target=_email_loop, daemon=True, name="email").start()
