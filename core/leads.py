"""Adding leads: cleaning, segment classification, de-duplication / merging, and scoring."""
import difflib
import json
import re

from . import db, relevance, scoring
from .library import SEGMENT_RULES
from .utils import (FREE_MAIL, canonical_country, city_country, clean, find_country, company_website, domain_of, extract_emails, find_city, find_gstin,
                    find_pincode, find_state, name_key, normalize_phone, phone_key, rank_emails, valid_email)

STAGES = ["New", "Contacted", "Follow-up", "Interested", "Sample Sent", "Negotiation", "Won", "Lost"]
IN_CONVERSATION = ("Interested", "Sample Sent", "Negotiation", "Won", "Lost")
_RULES = [(seg, re.compile(p, re.I)) for seg, p in SEGMENT_RULES]


# a segment detected from the business NAME that is specific enough to beat the listing category
_SPECIFIC = {"hing_trade", "temple_kitchen", "food_importer", "ayurveda_pharma", "namkeen_snacks", "pickle_papad",
             "institutional", "caterer"}


def _first(text):
    for seg, rx in _RULES:
        if text and rx.search(text):
            return seg
    return None


def classify(name="", category="", description="", keyword="", keyword_segment=None):
    """Rule-based segment detection. The listing category (e.g. Google's "Indian grocery store") is trusted most,
    unless the name says something more specific ("... Foodstuff Trading", "... Namkeen"); then the search
    keyword's segment; then the description."""
    by_cat, by_name = _first(category), _first(name)
    if by_cat == "spice_wholesaler" and not re.search(r"grocer|kirana|fmcg|dry ?fruit|spice|masala|food|provision",
                                                      category or "", re.I):
        by_cat = None      # "Cement Supplier", "Tent House Supplier": the word supplier says nothing about food
    if category and relevance.judge(name, category)[0] == "not":
        return by_name if by_name in _SPECIFIC else "other"
    if by_name in _SPECIFIC and by_name != by_cat:
        return by_name
    if by_cat:
        return by_cat
    if by_name:
        return by_name
    if keyword_segment:
        return keyword_segment
    return _first(f"{description} {keyword}") or "other"


def keyword_segment(keyword):
    if not keyword:
        return None
    r = db.q("SELECT segment FROM keywords WHERE lower(keyword)=lower(?)", (keyword,), one=True)
    return r["segment"] if r else None


def prepare(d, source=None):
    """Normalise a raw scraped/imported record into lead columns."""
    out = {}
    country = canonical_country(d.get("country")) or find_country(d.get("address") or "") \
        or city_country(find_city(d.get("city") or "") or "") or "India"
    out["country"] = country
    for k in ("name", "contact_person", "designation", "address", "city", "state", "category", "description",
              "source_url", "search_keyword", "product_interest", "notes", "tags", "stage"):
        if d.get(k):
            out[k] = clean(d[k])
    if not out.get("name"):
        return None
    out["name"] = out["name"][:200]

    phones = []
    for k in ("phone", "phone2", "phones"):
        v = d.get(k)
        if isinstance(v, (list, tuple)):
            phones += list(v)
        elif v:
            phones += re.split(r"[,/;|]", str(v))
    normed = []
    for p in phones:
        n, t = normalize_phone(p, country)
        if n and n not in [x[0] for x in normed]:
            normed.append((n, t))
    normed.sort(key=lambda x: {"mobile": 0, "phone": 1}.get(x[1], 2))
    if normed:
        out["phone"], out["phone_type"] = normed[0]
    if len(normed) > 1:
        out["phone2"] = normed[1][0]

    site = company_website(d.get("website"))
    if site:
        out["website"] = site
        out["domain"] = domain_of(site)

    emails = []
    for k in ("email", "email2", "emails"):
        v = d.get(k)
        if isinstance(v, (list, tuple)):
            emails += list(v)
        elif v:
            emails += extract_emails(str(v)) or ([str(v).strip().lower()] if valid_email(str(v)) else [])
    emails = rank_emails([e for e in emails if valid_email(e)], out.get("domain"))
    if emails:
        out["email"] = emails[0]
        out["email_status"] = d.get("email_status") or "found"
        if len(emails) > 1:
            out["email2"] = emails[1]
        if not out.get("domain"):
            dom = emails[0].split("@")[1]
            if dom not in FREE_MAIL:
                out["domain"] = dom
                out.setdefault("website", "http://" + dom)

    addr = out.get("address", "")
    if not out.get("city"):
        out["city"] = find_city(addr) or find_city(d.get("location") or "")
    else:
        out["city"] = find_city(out["city"]) or out["city"]
    if country == "India":
        if not out.get("state"):
            out["state"] = find_state(addr, out.get("city"))
        out["pincode"] = d.get("pincode") or find_pincode(addr)
        gst, gst_state = find_gstin(d.get("gstin") or addr or d.get("description") or "")
        if gst:
            out["gstin"] = gst
            out["state"] = out.get("state") or gst_state
    else:
        out["pincode"] = d.get("pincode")

    try:
        if d.get("rating") not in (None, ""):
            r = float(str(d["rating"]).replace(",", "."))
            if 0 < r <= 5:
                out["rating"] = r
    except Exception:
        pass
    try:
        if d.get("reviews") not in (None, ""):
            out["reviews"] = int(re.sub(r"\D", "", str(d["reviews"])) or 0)
    except Exception:
        pass
    if source and (out.get("rating") or out.get("reviews")):
        out["ratings"] = json.dumps({source: {"rating": out.get("rating"), "reviews": out.get("reviews") or 0}})
    for k in ("deal_value", "monthly_volume_kg"):
        try:
            if d.get(k) not in (None, ""):
                out[k] = float(d[k])
        except Exception:
            pass

    if d.get("signals"):
        out["signals"] = json.dumps(d["signals"]) if isinstance(d["signals"], dict) else d["signals"]
    if d.get("socials"):
        out["socials"] = json.dumps(d["socials"]) if isinstance(d["socials"], dict) else d["socials"]
    if d.get("site_text"):
        out["site_text"] = d["site_text"][:6000]

    seg = d.get("segment")
    if not seg:
        seg = classify(out.get("name", ""), out.get("category", ""), out.get("description", ""),
                       out.get("search_keyword", ""), keyword_segment(out.get("search_keyword")))
    if country != "India" and seg in ("spice_wholesaler", "exporter_importer"):
        seg = "food_importer"  # abroad, spice wholesalers / traders are the importers & distributors we want
    out["segment"] = seg
    return {k: v for k, v in out.items() if v not in (None, "")}


def _primary_rating(ratings, cur=None):
    """Rating + review count shown in tables: Google's if we have it, else the source with most reviews."""
    pairs = [(s, v) for s, v in ratings.items() if isinstance(v, dict)]
    g = next((v for s, v in pairs if s == "manual"), None) or \
        next((v for s, v in pairs if s == "google_maps" and (v.get("reviews") or v.get("rating"))), None)
    best = g or (max((v for _, v in pairs), key=lambda v: (v.get("reviews") or 0, v.get("rating") or 0)) if pairs else None)
    if not best:
        return {}
    return {"rating": best.get("rating"), "reviews": best.get("reviews") or 0}


def find_duplicate(rec):
    keys = [phone_key(rec.get("phone")), phone_key(rec.get("phone2"))]
    for k in filter(None, keys):
        r = db.q("SELECT id FROM leads WHERE substr(replace(phone,'+91',''),-10)=? OR substr(replace(phone2,'+91',''),-10)=? LIMIT 1",
                 (k, k), one=True)
        if r:
            return r["id"]
    for e in filter(None, [rec.get("email"), rec.get("email2")]):
        r = db.q("SELECT id FROM leads WHERE lower(email)=? OR lower(email2)=? LIMIT 1", (e, e), one=True)
        if r:
            return r["id"]
    dom = rec.get("domain")
    if dom and dom not in FREE_MAIL:
        r = db.q("SELECT id FROM leads WHERE domain=? LIMIT 1", (dom,), one=True)
        if r:
            return r["id"]
    nk = name_key(rec.get("name"))
    if nk and len(nk) >= 4:
        city = rec.get("city")
        cands = db.q("SELECT id, name FROM leads WHERE city IS ? OR city=?", (city, city)) if city else \
            db.q("SELECT id, name FROM leads WHERE city IS NULL")
        for c in cands:
            ck = name_key(c["name"])
            if ck == nk:
                return c["id"]
            sm = difflib.SequenceMatcher(None, ck, nk)
            if sm.real_quick_ratio() >= 0.9 and sm.quick_ratio() >= 0.9 and sm.ratio() >= 0.92:
                return c["id"]
    return None


def merge_into(lead_id, rec, source=None):
    cur = db.q("SELECT * FROM leads WHERE id=?", (lead_id,), one=True)
    upd = {}
    for k, v in rec.items():
        if k in ("rating", "reviews"):
            continue  # handled together below
        if k == "ratings":
            try:
                a = json.loads(cur.get("ratings") or "{}")
                a.update(json.loads(v))
                upd["ratings"] = json.dumps(a)
                upd.update(_primary_rating(a, cur))
            except Exception:
                pass
            continue
        if k in ("signals", "socials"):
            try:
                a = json.loads(cur.get(k) or "{}")
                a.update({kk: vv for kk, vv in json.loads(v).items() if vv})
                upd[k] = json.dumps(a)
            except Exception:
                pass
            continue
        if k == "segment" and cur.get("segment") not in (None, "", "other"):
            continue
        if k in ("stage", "tags"):
            continue
        if cur.get(k) in (None, "", 0):
            upd[k] = v
        elif k in ("description", "site_text") and len(str(v)) > len(str(cur.get(k) or "")):
            upd[k] = v
    if "ratings" not in rec and (rec.get("rating") or rec.get("reviews")) and not (cur.get("rating") or cur.get("reviews")):
        upd["rating"], upd["reviews"] = rec.get("rating"), rec.get("reviews")
    # extra phones/emails go to the secondary slot
    if rec.get("phone") and phone_key(rec["phone"]) not in (phone_key(cur.get("phone")), phone_key(cur.get("phone2"))):
        if not cur.get("phone2"):
            upd["phone2"] = rec["phone"]
    if rec.get("email") and rec["email"] not in (cur.get("email"), cur.get("email2")) and not cur.get("email2") and cur.get("email"):
        upd["email2"] = rec["email"]
    srcs = json.loads(cur.get("sources") or "[]")
    if source and source not in srcs:
        srcs.append(source)
        upd["sources"] = json.dumps(srcs)
    if upd:
        upd["updated_at"] = db.now()
        db.update("leads", lead_id, upd)
    return lead_id


def upsert(raw, source="manual", rescore=True):
    """Add a lead or merge it into an existing duplicate. Returns (lead_id, 'added'|'merged'|None)."""
    rec = prepare(raw, source)
    if not rec:
        return None, None
    dup = find_duplicate(rec)
    if dup:
        merge_into(dup, rec, source)
        if rescore:
            scoring.rescore(dup)
        return dup, "merged"
    rec.setdefault("stage", "New")
    rec["source"] = source
    rec["sources"] = json.dumps([source])
    rec["created_at"] = rec["updated_at"] = db.now()
    lid = db.insert("leads", rec)
    if rescore:
        scoring.rescore(lid)
    return lid, "added"


def set_stage(lead_id, stage, note=None):
    cur = db.q("SELECT stage FROM leads WHERE id=?", (lead_id,), one=True)
    if not cur or cur["stage"] == stage:
        return
    db.update("leads", lead_id, {"stage": stage, "updated_at": db.now()})
    db.log_activity(lead_id, "stage", outcome=None, subject=f"{cur['stage']} → {stage}", body=note)
    if stage in IN_CONVERSATION:
        # once you're talking to them (or the deal is closed), automated cold follow-ups would be awkward
        db.x("UPDATE enrollments SET status='stopped' WHERE lead_id=? AND status='active'", (lead_id,))
    scoring.rescore(lead_id)


def find_duplicate_groups(limit=200):
    """Groups of possible duplicates already in the DB (same phone / email / domain / name+city)."""
    groups = []
    seen = set()
    for col, expr in (("phone", "substr(replace(phone,'+91',''),-10)"), ("email", "lower(email)"), ("domain", "domain")):
        rows = db.q(f"SELECT {expr} AS k, group_concat(id) AS ids FROM leads WHERE {col} IS NOT NULL AND {col}!='' "
                    f"GROUP BY k HAVING count(*)>1 LIMIT ?", (limit,))
        for r in rows:
            ids = tuple(sorted(int(i) for i in r["ids"].split(",")))
            if ids not in seen:
                seen.add(ids)
                groups.append({"reason": f"same {col}", "key": r["k"], "ids": list(ids)})
    rows = db.q("SELECT id, name, city FROM leads")
    buckets = {}
    for r in rows:
        buckets.setdefault((name_key(r["name"]), r["city"]), []).append(r["id"])
    for (nk, city), ids in buckets.items():
        if len(ids) > 1 and nk:
            t = tuple(sorted(ids))
            if t not in seen:
                seen.add(t)
                groups.append({"reason": "same name & city", "key": f"{nk} / {city}", "ids": list(t)})
    return groups[:limit]


def merge_leads(keep_id, other_ids):
    keep = db.q("SELECT * FROM leads WHERE id=?", (keep_id,), one=True)
    if not keep:
        return
    for oid in other_ids:
        if oid == keep_id:
            continue
        o = db.q("SELECT * FROM leads WHERE id=?", (oid,), one=True)
        if not o:
            continue
        rec = {k: v for k, v in o.items() if k not in ("id", "created_at", "updated_at", "score", "grade",
                                                       "score_breakdown", "sources", "source")}
        merge_into(keep_id, rec)
        srcs = set(json.loads(db.q("SELECT sources FROM leads WHERE id=?", (keep_id,), one=True)["sources"] or "[]"))
        srcs |= set(json.loads(o.get("sources") or "[]"))
        db.update("leads", keep_id, {"sources": json.dumps(sorted(srcs))})
        for t in ("activities", "tasks", "email_log"):
            db.x(f"UPDATE {t} SET lead_id=? WHERE lead_id=?", (keep_id, oid))
        db.x("UPDATE OR IGNORE enrollments SET lead_id=? WHERE lead_id=?", (keep_id, oid))
        db.x("DELETE FROM enrollments WHERE lead_id=?", (oid,))
        db.x("DELETE FROM leads WHERE id=?", (oid,))
    scoring.rescore(keep_id)


def delete_leads(ids):
    for i in ids:
        for t in ("activities", "tasks", "enrollments", "lead_jobs", "seen_places"):
            db.x(f"DELETE FROM {t} WHERE lead_id=?", (i,))
        db.x("DELETE FROM leads WHERE id=?", (i,))
    if ids and not db.q("SELECT 1 FROM leads LIMIT 1", one=True):
        db.x("DELETE FROM searches_done")   # list emptied: a fresh start may search everything again
