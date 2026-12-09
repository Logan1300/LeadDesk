"""First-run setup: keywords, templates, a default email sequence and sensible settings."""
import json

from . import db
from .library import CALL_SCRIPTS, CITIES, DEFAULT_TEMPLATES, KEYWORDS, MARKET_OF_INDIA_TEMPLATES
from .world import GLOBAL_CITIES, GLOBAL_KEYWORDS, GLOBAL_TEMPLATES, INDIA_EXTRA_KEYWORDS, INDIA_TRADE_AREAS

SEED_VERSION = 5

DEFAULT_PROFILE = {
    "company": "Shri Ishan Industries", "sender_name": "Manuraj Verma", "phone": "", "email": "", "website": "",
    "products": "Hing Powder, Hing Dana and Hing Premium", "city": "Delhi",
}
DEFAULT_SCRAPER = {
    "headless": False, "browser_channel": "auto", "delay_min": 2, "delay_max": 5, "maps_open_each_place": True,
    "open_profiles": True, "max_profiles_per_search": 25, "find_websites": True, "guess_emails": False,
    "default_limit": 40,
    # cross-check: look Google Maps leads up on B2B directories to add GST, TrustSEAL, ratings and verification
    "crosscheck_indiamart": True, "crosscheck_justdial": False, "crosscheck_max": 40,
    "crosscheck_segments": ["hing_trade", "spice_manufacturer", "namkeen_snacks", "spice_wholesaler", "pickle_papad",
                            "food_processing", "exporter_importer", "food_importer", "ayurveda_pharma", "institutional",
                            "retail_chain", "caterer", "other"],
}


def seed():
    db.init_db()
    if not db.get_setting("seeded"):
        for k, seg, pr in KEYWORDS:
            db.x("INSERT OR IGNORE INTO keywords(keyword, segment, priority, active) VALUES(?,?,?,1)", (k, seg, pr))
        ids = {}
        for t in DEFAULT_TEMPLATES:
            ids[t["name"]] = db.insert("templates", {**t, "created_at": db.now(), "updated_at": db.now()})
        steps = [
            {"day": 0, "template_id": "auto"},
            {"day": 3, "template_id": ids["Follow-up 1 — bump"]},
            {"day": 7, "template_id": ids["Follow-up 2 — value + sample"]},
            {"day": 14, "template_id": ids["Follow-up 3 — close the loop"]},
        ]
        db.insert("sequences", {"name": "Standard 4-touch (intro + 3 follow-ups)", "active": 1,
                                "steps": json.dumps(steps), "created_at": db.now()})
        db.set_setting("profile", DEFAULT_PROFILE)
        db.set_setting("scraper", DEFAULT_SCRAPER)
        db.set_setting("call_scripts", CALL_SCRIPTS)
        db.set_setting("seeded", True)
    if (db.get_setting("seed_version", 1) or 1) < 2:
        seed_v2()
    if (db.get_setting("seed_version", 1) or 1) < 3:
        seed_v3()
    if (db.get_setting("seed_version") or 0) < 4:
        seed_v4()
    if (db.get_setting("seed_version") or 0) < 5:
        seed_v5()
    if not db.q("SELECT 1 FROM leads LIMIT 1", one=True):
        db.x("DELETE FROM searches_done")   # no leads: nothing counts as "already searched"
    # settings added in later versions
    sc = db.get_setting("scraper", {}) or {}
    for k, v in DEFAULT_SCRAPER.items():
        sc.setdefault(k, v)
    db.set_setting("scraper", sc)


def seed_v2():
    """Global markets, cities table, market-aware templates. Safe to run on an existing database."""
    for c, st, tier in CITIES:
        db.x("INSERT OR IGNORE INTO cities(name, city, region, country, tier, active) VALUES(?,?,?,?,?,1)",
             (c, c, st, "India", tier))
    for name, c, st, tier in INDIA_TRADE_AREAS:
        db.x("INSERT OR IGNORE INTO cities(name, city, region, country, tier, active) VALUES(?,?,?,?,?,1)",
             (name, c, st, "India", tier))
    for name, c, region, country, tier in GLOBAL_CITIES:
        db.x("INSERT OR IGNORE INTO cities(name, city, region, country, tier, active) VALUES(?,?,?,?,?,1)",
             (name, c, region, country, tier))
    db.x("UPDATE keywords SET market='india' WHERE market IS NULL OR market=''")
    for k, seg, pr, market in GLOBAL_KEYWORDS + INDIA_EXTRA_KEYWORDS:
        cur = db.q("SELECT id, market FROM keywords WHERE keyword=?", (k,), one=True)
        if cur:  # same words used in India and abroad (e.g. "spice wholesaler")
            if cur["market"] != market:
                db.x("UPDATE keywords SET market='both' WHERE id=?", (cur["id"],))
        else:
            db.x("INSERT INTO keywords(keyword, segment, priority, active, market) VALUES(?,?,?,1,?)", (k, seg, pr, market))
    for name, market in MARKET_OF_INDIA_TEMPLATES.items():
        db.x("UPDATE templates SET market=? WHERE name=? AND (market IS NULL OR market='')", (market, name))
    for t in GLOBAL_TEMPLATES:
        if not db.q("SELECT id FROM templates WHERE name=?", (t["name"],), one=True):
            db.insert("templates", {**t, "created_at": db.now(), "updated_at": db.now()})
    db.x("UPDATE leads SET country='India' WHERE country IS NULL OR country=''")
    db.set_setting("seed_version", 2)


def seed_v3():
    """All Indian states with their cities and district towns (core/india.py). Existing rows keep your edits."""
    from .india import STATES_CITIES
    rows = []
    for state, places in STATES_CITIES.items():
        for label, city, tier in places:
            rows.append((label, city, state, "India", tier))
    db.xmany("INSERT OR IGNORE INTO cities(name, city, region, country, tier, active) VALUES(?,?,?,?,?,1)", rows)
    # older rows (from v2) without a state get one
    for state, places in STATES_CITIES.items():
        for label, city, tier in places:
            db.x("UPDATE cities SET region=? WHERE name=? AND country='India' AND (region IS NULL OR region='')",
                 (state, label))
    db.set_setting("seed_version", 3)


def seed_v4():
    """Search sessions: give leads found before 4.2.8 the session (job) that was running when they were added."""
    js = db.q("SELECT id, started_at, finished_at FROM jobs WHERE type='scrape' AND started_at IS NOT NULL ORDER BY started_at")
    for n, j in enumerate(js):
        nxt = js[n + 1]["started_at"] if n + 1 < len(js) else None
        end = j["finished_at"] or nxt or "9999-12-31"
        db.x("""UPDATE leads SET first_job_id=? WHERE first_job_id IS NULL AND created_at>=? AND created_at<=?
                AND coalesce(sources, '') NOT LIKE '%manual%' AND coalesce(sources, '') NOT LIKE '%import%'""",
             (j["id"], j["started_at"], end))
        db.x("""INSERT OR IGNORE INTO lead_jobs(lead_id, job_id, how, at)
                SELECT id, ?, 'new', created_at FROM leads WHERE first_job_id=?""", (j["id"], j["id"]))
    # Google Maps places already in the list, so new searches skip opening them
    from .jobs import place_key
    for r in db.q("SELECT id, source_url FROM leads WHERE source_url LIKE '%/maps/place/%'"):
        k = place_key(r["source_url"])
        if k:
            db.x("INSERT OR IGNORE INTO seen_places(place, lead_id, at) VALUES(?,?,?)", (k, r["id"], db.now()))
    sc = db.get_setting("scoring", {}) or {}
    if sc.get("thresholds") == {"A": 65, "B": 45, "C": 28}:
        sc.pop("thresholds")             # still the old defaults: take the new ones
    rp = sc.get("reputation") or {}
    for k, old in (("volume_max", 12), ("stars_max", 8)):
        if rp.get(k) == old:
            rp.pop(k)
    db.set_setting("scoring", sc)
    # 4.2.8 grading: "is it a hing buyer?" gate + smaller review weight -> re-grade every lead once
    db.insert("jobs", {"type": "rescore", "params": "{}", "status": "queued", "created_at": db.now(), "log": ""})
    db.set_setting("seed_version", 4)


def seed_v5():
    """4.2.9: every lead's real state/city from its own address, and its business type from its Google category and
    name (not the keyword searched); then re-grade everything once."""
    from . import leads
    from .utils import city_states, locate
    for r in db.q("SELECT id, name, category, description, search_keyword, address, city, state, country, segment "
                  "FROM leads"):
        upd = {}
        if (r["country"] or "India") == "India" and r["address"]:
            st, c = locate(r["address"])
            if st and st != r["state"]:
                upd["state"] = st
            cs = city_states(r["city"]) if r["city"] else set()
            if st and c and (not r["city"] or (cs and st not in cs)) and c != r["city"]:
                upd["city"] = c
        seg = leads.classify(r["name"] or "", r["category"] or "", r["description"] or "", r["search_keyword"] or "",
                             leads.keyword_segment(r["search_keyword"]), r["country"] or "India")
        # only replace a type that came from the searched keyword (the old automatic rule), never one you chose
        if seg != r["segment"] and (r["segment"] in (None, "", "other") or
                                    r["segment"] == leads.keyword_segment(r["search_keyword"])):
            upd["segment"] = seg
        if upd:
            db.update("leads", r["id"], upd)
    if not db.q("SELECT 1 FROM jobs WHERE type='rescore' AND status='queued'", one=True):
        db.insert("jobs", {"type": "rescore", "params": "{}", "status": "queued", "created_at": db.now(), "log": ""})
    db.set_setting("seed_version", 5)
