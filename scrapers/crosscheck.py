"""Cross-check: take a lead found on Google Maps and look the same business up on IndiaMART / JustDial.

A match adds what Google doesn't have — GST number, TrustSEAL / verified badges, nature of business
(manufacturer, wholesaler…), year established, contact person, and a second rating — and the lead earns
"found on several directories" points. Only the best leads are checked, so it stays quick and light."""
import difflib
import json
import re
from urllib.parse import quote, quote_plus

from core import db, leads, scoring
from core.utils import name_key
from .sources import SOURCES, _to_lead

GENERIC = {"the", "and", "of", "shop", "store", "stores", "foods", "food", "spices", "spice", "masala", "india",
           "industries", "enterprises", "traders", "trading", "products", "company", "co", "pvt", "ltd", "sons",
           "brothers", "group", "international", "agency", "agencies", "restaurant", "hotel", "caterers", "sweets",
           "shree", "shri", "sri", "new", "mart"}


def similarity(a, b):
    ka, kb = name_key(a), name_key(b)
    if not ka or not kb:
        return 0.0
    seq = difflib.SequenceMatcher(None, ka, kb).ratio()
    ta = {w for w in ka.split() if w not in GENERIC and len(w) > 1}
    tb = {w for w in kb.split() if w not in GENERIC and len(w) > 1}
    if not ta or not tb:
        return seq * 0.9
    tok = len(ta & tb) / len(ta | tb)
    contains = 1.0 if (ta <= tb or tb <= ta) else 0.0
    return max(seq, tok, 0.85 * contains if len(ta & tb) else 0)


def best_match(lead, recs, threshold=0.72):
    city = (lead.get("city") or "").lower()
    best, best_s = None, 0
    for r in recs:
        rc = (r.get("city") or "").lower()
        if city and rc and rc != city:
            continue
        s = similarity(lead["name"], r.get("name") or "")
        if s > best_s:
            best, best_s = r, s
    return (best, best_s) if best_s >= threshold else (None, best_s)


def _search_url(site, lead):
    name = re.sub(r"\s+", " ", lead["name"])[:60]
    city = lead.get("city") or ""
    if site == "indiamart":
        return f"{SOURCES['indiamart'].BASE}/search.mp?ss={quote_plus(name)}" + (f"&cq={quote_plus(city)}" if city else "")
    if site == "justdial":
        slug = "-".join(w for w in re.split(r"[^A-Za-z0-9]+", name) if w)
        return f"https://www.justdial.com/{quote(city.replace(' ', '-') or 'India')}/{quote(slug)}"
    raise ValueError(site)


def crosscheck_lead(lead_id, b, sites, log=print):
    lead = db.q("SELECT * FROM leads WHERE id=?", (lead_id,), one=True)
    if not lead or (lead.get("country") or "India") != "India":
        return {}
    try:
        signals = json.loads(lead.get("signals") or "{}")
    except Exception:
        signals = {}
    result = {}
    for site in sites:
        if b.ctx and b.ctx.cancelled():
            break
        src = SOURCES[site]
        url = _search_url(site, lead)
        if not b.goto(url):
            result[site] = "error"
            continue
        b.scroll(2)
        recs = src.parse_listing(b.html(), b.page.url)
        m, s = best_match(lead, recs)
        if not m:
            result[site] = "not found"
            signals[f"crosscheck_{site}"] = "not found"
            log(f"  · {lead['name']}: not found on {src.label}")
            b.pause()
            continue
        if (m.get("profile") or "").startswith("http") and b.goto(m["profile"]):
            extra = src.parse_profile(b.html(), m["profile"])
            for k, v in extra.items():
                if k in ("phones", "emails"):
                    m[k] = list(dict.fromkeys((m.get(k) or []) + list(v or [])))
                elif k == "signals":
                    m.setdefault("signals", {}).update(v or {})
                elif v and not m.get(k):
                    m[k] = v
        raw = _to_lead(m, site, None, lead.get("city"), "India")
        raw.pop("_source", None)
        raw["name"] = lead["name"]  # keep our name; we only want the extra facts
        rec = leads.prepare(raw, site)
        if rec:
            leads.merge_into(lead_id, rec, site)
        signals = json.loads(db.q("SELECT signals FROM leads WHERE id=?", (lead_id,), one=True)["signals"] or "{}")
        signals[f"crosscheck_{site}"] = f"matched “{m.get('name')}”"
        result[site] = "matched"
        got = [k for k in ("gstin", "contact_person", "rating") if m.get(k)] + \
              [k for k in ("trustseal", "nature_of_business", "established") if (m.get("signals") or {}).get(k)]
        log(f"  ✓ {lead['name']}: matched on {src.label} as “{m.get('name')}” ({int(s * 100)}% name match)"
            + (f" — added {', '.join(got)}" if got else ""))
        b.pause()
    db.update("leads", lead_id, {"signals": json.dumps(signals), "crosschecked_at": db.now()})
    scoring.rescore(lead_id)
    return result


def pick_for_crosscheck(ids, cfg):
    """Which of these leads deserve a cross-check: Indian leads, best first; IndiaMART only for B2B segments."""
    if not ids:
        return []
    rows = db.q(f"SELECT id, segment, country, crosschecked_at FROM leads WHERE id IN ({','.join('?' * len(ids))}) "
                f"AND do_not_contact=0 ORDER BY score DESC", ids)
    segs = set(cfg.get("crosscheck_segments") or [])
    out = []
    for r in rows:
        if (r["country"] or "India") != "India" or r["crosschecked_at"]:
            continue
        sites = []
        if cfg.get("crosscheck_indiamart") and (not segs or r["segment"] in segs):
            sites.append("indiamart")
        if cfg.get("crosscheck_justdial"):
            sites.append("justdial")
        if sites:
            out.append((r["id"], sites))
    return out[: int(cfg.get("crosscheck_max", 40))]
