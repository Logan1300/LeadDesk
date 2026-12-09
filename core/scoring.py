"""Explainable lead scoring (0-100):

    Fit (max 40)         who they are — segment, size, hing-relevant words, priority city, GST, listed on several sites
  + Reputation (max 11)  star rating AND number of reviews (Google Maps first, then JustDial / IndiaMART)
  + Reach (max 15)       can we contact them — mobile/WhatsApp, company email, website, named person
  + Engagement (-30..30) how they responded to calls, emails and samples

Reputation uses two ideas so the numbers can't be gamed by tiny review counts:
  * Volume points grow with the logarithm of the review count (10 → 100 → 1,000 reviews each add similar points),
    because review count is the best public signal of how busy — and how big a hing buyer — a business is.
  * Star points use a "smoothed" rating: every business starts with a few imaginary average reviews, so
    5.0★ from 3 reviews does not beat 4.5★ from 900 reviews.
All weights are editable in Settings → Lead scoring."""
import json
import math
import re
from datetime import datetime, timedelta

from . import db, relevance
from .library import RELEVANCE_TERMS, SEGMENTS, SIZE_TERMS
from .utils import FREE_MAIL

DIRECTORY_SOURCES = {"google_maps": "Google Maps", "indiamart": "IndiaMART", "tradeindia": "TradeIndia",
                     "justdial": "JustDial"}

DEFAULT_CONFIG = {
    "segment_weights": {k: v["weight"] for k, v in SEGMENTS.items()},
    "priority_cities": ["Delhi", "Ghaziabad", "Noida", "Gurugram", "Faridabad", "Hathras", "Agra", "Jaipur",
                        "Mumbai", "Ahmedabad", "Indore", "Rajkot", "Bikaner", "Surat"],
    "thresholds": {"A": 58, "B": 40, "C": 25},   # 4.2.8: scaled with the smaller review weight
    "reputation": {
        "volume_max": 8,           # points for review count (research: reviews are a weak size signal — keep small)
        "volume_full_at": 1000,    # shops, hotels, restaurants: this many reviews (or more) earns all volume points
        "volume_full_at_b2b": 150,  # factories, wholesalers, importers rarely get Google reviews: full points much sooner
        "stars_max": 3,            # points for star rating (weakest signal: ratings are easy to fake)
        "stars_floor": 3.5,        # smoothed rating at or below this earns 0 star points
        "stars_top": 4.7,          # smoothed rating at or above this earns all star points
        "prior_reviews": 10,       # imaginary reviews added before smoothing
        "prior_rating": 4.0,       # ...at this rating
        "poor_penalty": 4,         # minus points for a clearly poor rating (smoothed < 3.3 with 20+ reviews)
    },
    "stage_points": {"New": 0, "Contacted": 2, "Follow-up": 4, "Interested": 12, "Sample Sent": 16,
                     "Negotiation": 20, "Won": 25, "Lost": -25},
    "outcome_points": {"interested": 12, "call_back": 5, "sample_requested": 14, "price_asked": 10,
                       "not_interested": -15, "wrong_number": -12, "no_answer": -1, "busy": 0,
                       "switched_off": -1, "already_supplier": -4, "replied": 15, "positive_reply": 18,
                       "negative_reply": -15},
}

# Businesses that sell to other businesses: few walk-in customers, so few Google reviews even when large
B2B_SEGMENTS = {"hing_trade", "spice_manufacturer", "namkeen_snacks", "spice_wholesaler", "pickle_papad",
                "food_processing", "exporter_importer", "food_importer", "ayurveda_pharma", "institutional"}
# Points that only an IndiaMART / JustDial / TradeIndia record can give (GST 2 + listed on several sites 4)
DIRECTORY_ONLY_POINTS = 6
FIT_MAX = 40


def maps_only(lead):
    """True when nothing but Google Maps (or the lead's own website / your import) was used: no Indian B2B
    directory was searched or cross-checked for it, so GST and 'listed on several sites' could not be known."""
    try:
        srcs = set(json.loads(lead.get("sources") or "[]"))
    except Exception:
        srcs = set()
    if srcs & {"indiamart", "tradeindia", "justdial"}:
        return False
    if (lead.get("country") or "India") != "India":
        return True  # Indian directories don't apply abroad
    return not lead.get("crosschecked_at")


SOURCE_NAMES = {"manual": "entered by you", "google_maps": "Google", "justdial": "JustDial", "indiamart": "IndiaMART", "tradeindia": "TradeIndia"}


def config():
    cfg = json.loads(json.dumps(DEFAULT_CONFIG))
    saved = db.get_setting("scoring", {}) or {}
    for k, v in saved.items():
        if isinstance(v, dict) and isinstance(cfg.get(k), dict):
            cfg[k].update(v)
        else:
            cfg[k] = v
    return cfg


def _parse(ts):
    try:
        return datetime.strptime(ts, "%Y-%m-%d %H:%M:%S")
    except Exception:
        return None


def best_rating(lead):
    """(rating, reviews, source) to score on: Google Maps if present, else the source with most reviews."""
    try:
        ratings = json.loads(lead.get("ratings") or "{}")
    except Exception:
        ratings = {}
    pairs = [(s, float(v.get("rating") or 0), int(v.get("reviews") or 0)) for s, v in ratings.items()
             if isinstance(v, dict) and (v.get("rating") or v.get("reviews"))]
    g = next((p for p in pairs if p[0] == "manual"), None) or next((p for p in pairs if p[0] == "google_maps" and p[2]), None)
    if g:
        return g[1], g[2], g[0]
    if pairs:
        p = max(pairs, key=lambda x: (x[2], x[1]))
        return p[1], p[2], p[0]
    if lead.get("rating") or lead.get("reviews"):
        return float(lead.get("rating") or 0), int(lead.get("reviews") or 0), None
    return 0.0, 0, None


def reputation(rating, reviews, rc, b2b=False):
    """Returns (points, [(label, points)]) for a rating / review count pair."""
    parts = []
    if not reviews and not rating:
        return 0, [("No rating / reviews found", 0)]
    n = max(0, int(reviews or 0))
    vol = 0
    full_at = rc.get("volume_full_at_b2b", 150) if b2b else rc["volume_full_at"]
    if n:
        vol = rc["volume_max"] * math.log10(1 + n) / math.log10(1 + max(2, full_at))
        vol = int(round(min(rc["volume_max"], vol)))
    star_pts = 0
    if rating:
        m, c = rc["prior_reviews"], rc["prior_rating"]
        adj = (n * rating + m * c) / (n + m) if (n + m) else rating
        span = max(0.1, rc["stars_top"] - rc["stars_floor"])
        star_pts = int(round(rc["stars_max"] * min(1, max(0, (adj - rc["stars_floor"]) / span))))
        if adj < 3.3 and n >= 20:
            star_pts = -int(rc["poor_penalty"])
    label_n = f"{n:,} review{'s' if n != 1 else ''}" if n else "no review count"
    if vol:
        bench = f"{int(full_at):,}+ earns full points for {'B2B firms' if b2b else 'shops, hotels & restaurants'}"
        parts.append((f"{label_n} ({bench})", vol))
    if rating:
        parts.append((f"{rating:.1f}★ rating" + (" — poorly rated" if star_pts < 0 else
                                                 " — few reviews, counted cautiously" if n < 10 else ""), star_pts))
    return vol + star_pts, parts


def compute(lead, activities=None, cfg=None):
    cfg = cfg or config()
    parts = []  # [label, points, group]

    if lead.get("do_not_contact"):
        return 0, "D", 0, 0, 0, 0, [["Do-not-contact", 0, "flag"]]
    try:
        signals = json.loads(lead.get("signals") or "{}")
    except Exception:
        signals = {}
    if signals.get("closed"):
        return 0, "D", 0, 0, 0, 0, [["Google Maps shows this business as permanently closed", 0, "flag"]]

    # ---------------- FIT (max 40) ----------------
    fit = 0
    seg = lead.get("segment") or "other"
    sw = int(cfg["segment_weights"].get(seg, 5))
    fit += sw
    parts.append([f"Segment: {SEGMENTS.get(seg, {}).get('label', seg)}", sw, "fit"])

    text = " ".join(str(lead.get(k) or "") for k in ("name", "category", "description", "site_text")).lower()
    text += " " + " ".join(str(v) for v in signals.values()).lower()

    size_pts, size_hits = 0, []
    for pat, pts in SIZE_TERMS.items():
        m = re.search(pat, text, re.I | re.S)
        if m:
            size_pts += pts
            hit = m.group(0).strip()
            size_hits.append(hit if len(hit) <= 25 else hit.split()[-1])
    size_pts = min(size_pts, 8)
    if size_pts:
        fit += size_pts
        parts.append([f"Size signals: {', '.join(size_hits[:4])}", size_pts, "fit"])

    hits = sorted({t for t in RELEVANCE_TERMS if t in text})
    rel = 4 if len(hits) >= 6 else 3 if len(hits) >= 3 else 1 if hits else 0
    if rel:
        fit += rel
        parts.append([f"Relevant terms: {', '.join(hits[:5])}", rel, "fit"])

    if lead.get("city") and lead["city"] in cfg.get("priority_cities", []):
        fit += 3
        parts.append([f"Priority city ({lead['city']})", 3, "fit"])
    if lead.get("gstin"):
        fit += 2
        parts.append(["GST registered", 2, "fit"])
    try:
        srcs = [s for s in json.loads(lead.get("sources") or "[]") if s in DIRECTORY_SOURCES]
    except Exception:
        srcs = []
    if len(srcs) >= 2:
        pts = min(4, 2 * (len(srcs) - 1))
        fit += pts
        parts.append([f"Found on {' + '.join(DIRECTORY_SOURCES[s] for s in srcs)} (verified)", pts, "fit"])
    fit = min(fit, FIT_MAX)
    if maps_only(lead) and fit > 0:
        # GST / 'listed on several sites' were never checked: don't count those 6 points against the lead,
        # judge it out of what Google Maps can show (34) and scale back to 40
        scaled = min(FIT_MAX, int(round(fit * FIT_MAX / (FIT_MAX - DIRECTORY_ONLY_POINTS))))
        if scaled > fit:
            why = ("Outside India: no GST / Indian directory check, so Fit is judged on what Google Maps shows"
                   if (lead.get("country") or "India") != "India" else
                   "Google Maps only (no IndiaMART / JustDial check), so Fit is judged on what Maps shows")
            parts.append([why, scaled - fit, "fit"])
            fit = scaled

    # ---------------- REPUTATION (max 20) ----------------
    rc = cfg["reputation"]
    rating, reviews, rsrc = best_rating(lead)
    rep, rparts = reputation(rating, reviews, rc, b2b=seg in B2B_SEGMENTS)
    rep = max(-int(rc["poor_penalty"]), min(int(rc["volume_max"]) + int(rc["stars_max"]), rep))
    src_label = f" ({SOURCE_NAMES.get(rsrc, rsrc)})" if rsrc else ""
    for i, (lbl, pts) in enumerate(rparts):
        parts.append([lbl + (src_label if i == 0 else ""), pts, "reputation"])

    # ---------------- REACH (max 15) ----------------
    reach = 0
    ptype = lead.get("phone_type")
    if lead.get("phone"):
        pts = {"mobile": 5, "phone": 4}.get(ptype, 3)
        reach += pts
        parts.append([f"Phone ({ptype or 'number'})", pts, "reach"])
    if ptype == "mobile" or lead.get("whatsapp"):
        reach += 2
        parts.append(["WhatsApp-able", 2, "reach"])
    email = lead.get("email")
    if email and lead.get("email_status") != "bounced":
        dom = email.split("@")[-1]
        if lead.get("email_status") == "guessed":
            pts, lbl = 1, "Guessed email"
        elif dom in FREE_MAIL:
            pts, lbl = 3, "Email (free mail)"
        else:
            pts, lbl = 5, "Email (company domain)"
        reach += pts
        parts.append([lbl, pts, "reach"])
    if lead.get("website"):
        reach += 1
        parts.append(["Website", 1, "reach"])
    if lead.get("contact_person"):
        reach += 2
        parts.append(["Named contact person", 2, "reach"])
    reach = min(reach, 15)

    # ---------------- ENGAGEMENT (-30 .. +30) ----------------
    eng = 0
    sp = cfg["stage_points"].get(lead.get("stage") or "New", 0)
    if sp:
        eng += sp
        parts.append([f"Stage: {lead.get('stage')}", sp, "engagement"])
    op = cfg["outcome_points"]
    noanswer = 0
    best_pos, last_pos = 0, None
    for a in activities or []:
        o = a.get("outcome")
        if not o or o not in op:
            continue
        pts = op[o]
        if o in ("no_answer", "switched_off"):
            if noanswer < 4:
                noanswer += 1
                eng += pts
        elif pts > 0:
            dt = _parse(a.get("created_at") or "")
            if dt and datetime.now() - dt > timedelta(days=90):
                pts = pts // 2  # interest shown months ago counts for less
            best_pos = max(best_pos, pts)
            if dt and (last_pos is None or dt > last_pos):
                last_pos = dt
        else:
            eng += pts
            parts.append([f"Outcome: {o.replace('_', ' ')}", pts, "engagement"])
    if noanswer:
        parts.append([f"{noanswer} unanswered call(s)", -noanswer, "engagement"])
    if best_pos:
        eng += best_pos
        parts.append(["Best positive response", best_pos, "engagement"])
        if last_pos and datetime.now() - last_pos < timedelta(days=14):
            eng += 3
            parts.append(["Positive response in last 14 days", 3, "engagement"])
    eng = max(-30, min(30, eng))

    total = max(0, min(100, fit + rep + reach + eng))
    th = cfg["thresholds"]

    # ---------------- IS IT A HING BUYER AT ALL? (a gate, not points) ----------------
    # Decided from the business's own category / name / description, never from the keyword we searched.
    verdict, why = relevance.judge(lead.get("name"), lead.get("category"),
                                   " ".join(str(lead.get(k) or "") for k in ("description", "site_text"))[:1500],
                                   lead.get("search_keyword"), lead.get("relevant"))
    talked = best_pos > 0 or (lead.get("stage") in ("Interested", "Sample Sent", "Negotiation", "Won"))
    cap = None
    if verdict == "not" and not talked:
        cap, label = min(total, th["C"] - 1, 20), f"Not a hing buyer: {why}"
    elif verdict == "check" and not talked:
        cap, label = min(total, th["B"] - 1), f"Unclear if they use hing — at most grade C. {why}"
    elif verdict == "likely" and not talked:
        cap, label = min(total, th["A"] - 1), f"Probably a buyer — at most grade B until a call confirms. {why}"
    else:
        label = f"Hing buyer: {why}"
    parts.insert(0, [label, 0, "flag"])
    if cap is not None and cap < total:
        parts.insert(1, [f"Score capped at {cap}", cap - total, "flag"])
        total = cap
    if re.search(r"\b(hing|heeng|asafoet\w*)\b", lead.get("name") or "", re.I) and verdict != "not":
        parts.append(["Name says hing — may be a hing maker (a competitor) or a trader: ask whether they buy", 0, "flag"])

    grade = "A" if total >= th["A"] else "B" if total >= th["B"] else "C" if total >= th["C"] else "D"
    return total, grade, fit, rep, reach, eng, parts


def verdict_of(lead):
    return relevance.judge(lead.get("name"), lead.get("category"),
                           " ".join(str(lead.get(k) or "") for k in ("description", "site_text"))[:1500],
                           lead.get("search_keyword"), lead.get("relevant"))


def rescore(lead_id, cfg=None):
    lead = db.q("SELECT * FROM leads WHERE id=?", (lead_id,), one=True)
    if not lead:
        return None
    acts = db.q("SELECT outcome, created_at FROM activities WHERE lead_id=? AND outcome IS NOT NULL", (lead_id,))
    total, grade, fit, rep, reach, eng, parts = compute(lead, acts, cfg)
    v = verdict_of(lead)[0]
    upd = {"score": total, "grade": grade, "fit_score": fit, "rep_score": rep, "relevance": v,
           "reach_score": reach, "engagement_score": eng, "score_breakdown": json.dumps(parts)}
    if v == "not" and lead.get("segment") not in (None, "", "other") and not lead.get("relevant") == 0:
        upd["segment"] = "other"   # a cement supplier is not a "spice wholesaler" just because we searched for one
    db.update("leads", lead_id, upd)
    return total


def rescore_all():
    cfg = config()
    ids = [r["id"] for r in db.q("SELECT id FROM leads")]
    for i in ids:
        rescore(i, cfg)
    return len(ids)
