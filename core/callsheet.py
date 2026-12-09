"""Printable call sheets for the sales team (PDF).

Three layouts — detailed, standard, minimal — in English, Hindi or both. Leads are grouped by buyer category,
best leads first, and can be shared out between several callers (each caller gets their own pages).
The page is built as HTML and turned into a PDF by the Edge / Chrome already on the laptop, which also gets
Hindi letters right (most PDF libraries break the joined Hindi letters)."""
import html as _html
import json
import re
from datetime import datetime

from core import callplan, db
from core.library import SEGMENTS
from core.utils import display_phone

FORMATS = ("detailed", "standard", "minimal")
LANGS = ("en", "hi", "both")
SKIP_STAGES = ("Won", "Lost")          # customers already won, and leads marked Not interested / lost

SEG_HI = {
    "hing_trade": "हींग प्रोसेसर / व्यापारी", "spice_manufacturer": "मसाला निर्माता",
    "namkeen_snacks": "नमकीन व स्नैक्स निर्माता", "spice_wholesaler": "मसाला / किराना थोक व वितरक",
    "pickle_papad": "अचार, पापड़ व चटनी निर्माता", "food_processing": "रेडी-टू-ईट व फ़ूड प्रोसेसिंग",
    "food_importer": "आयातक व फ़ूड वितरक", "exporter_importer": "फ़ूड निर्यातक (भारत)",
    "hotel_chain": "होटल व रिसॉर्ट", "caterer": "कैटरर व बैंक्वेट", "institutional": "संस्थागत रसोई",
    "ayurveda_pharma": "आयुर्वेदिक व फ़ार्मा (पाचक)", "ethnic_grocery": "भारतीय / एशियाई किराना स्टोर",
    "retail_chain": "सुपरमार्केट / प्राइवेट लेबल", "temple_kitchen": "मंदिर व सामुदायिक रसोई",
    "restaurant": "रेस्टोरेंट व क्लाउड किचन", "sweets": "मिठाई की दुकान व हलवाई", "other": "अन्य",
}

# a short, specific reason for calling (research: a clear reason lifts success 2.1x — Gong)
REASON = {
    "hing_trade": ("Steady raw heeng at the right price, direct from the importer", "इम्पोर्टर से सीधे, सही रेट पर लगातार कच्ची हींग"),
    "spice_manufacturer": ("Same hing strength in every batch of your masala", "आपके मसाले के हर बैच में एक जैसी तेज़ हींग"),
    "namkeen_snacks": ("Strong frying-grade hing — the aroma customers notice", "तलने के लिए तेज़ हींग — वही खुशबू जो ग्राहक पहचानते हैं"),
    "spice_wholesaler": ("Good-margin hing direct from the importer, no middleman", "इम्पोर्टर से सीधे, अच्छे मार्जिन वाली हींग"),
    "pickle_papad": ("Consistent strong hing for achar and papad batches", "अचार और पापड़ के लिए एक जैसी तेज़ हींग"),
    "food_processing": ("Standardised hing matched to your recipe", "आपकी रेसिपी के हिसाब से एक जैसी हींग"),
    "food_importer": ("Export-ready hing packs, steady volumes", "एक्सपोर्ट पैकिंग में हींग, लगातार सप्लाई"),
    "exporter_importer": ("Export-ready hing packs, steady volumes", "एक्सपोर्ट पैकिंग में हींग, लगातार सप्लाई"),
    "hotel_chain": ("Stronger hing: chefs use less for the same flavour", "तेज़ हींग: शेफ़ कम डालें, स्वाद वही"),
    "caterer": ("Strong hing for bulk and Jain / no-onion menus", "बड़े ऑर्डर और जैन मेन्यू के लिए तेज़ हींग"),
    "institutional": ("Less hing per meal, same taste every shift", "हर खाने में कम हींग, हर शिफ्ट में वही स्वाद"),
    "ayurveda_pharma": ("Pure hing with lot-wise quality details", "लॉट-वार क्वालिटी के साथ शुद्ध हींग"),
    "ethnic_grocery": ("Fast-moving hing packs at importer prices", "इम्पोर्टर रेट पर जल्दी बिकने वाले हींग पैक"),
    "retail_chain": ("Private-label hing packs from our own import", "हमारे इम्पोर्ट से प्राइवेट-लेबल हींग पैक"),
    "temple_kitchen": ("Pure, strong hing for bhog and langar", "भोग और लंगर के लिए शुद्ध, तेज़ हींग"),
    "restaurant": ("Stronger hing for dal, sambar, kadhi — a smaller pinch", "दाल, सांभर, कढ़ी के लिए तेज़ हींग — कम मात्रा"),
    "sweets": ("Fresh strong hing for your namkeen counter", "आपके नमकीन काउंटर के लिए ताज़ी तेज़ हींग"),
    "grocery_retail": ("Better margin: hing direct from the importer", "बेहतर मार्जिन: इम्पोर्टर से सीधी हींग"),
    "grain_mill": ("Pure hing if you also grind masala", "अगर आप मसाला भी पीसते हैं तो शुद्ध हींग"),
    "other": ("Hing direct from the importer", "इम्पोर्टर से सीधे हींग"),
}

# label key -> (English, Hindi)
WORDS = {
    "title": ("Call sheet", "कॉल शीट"),
    "caller": ("Caller", "कॉल करने वाले"),
    "date": ("Date", "तारीख"),
    "leads": ("leads", "लीड"),
    "lead": ("lead", "लीड"),
    "business": ("Business", "फर्म का नाम"),
    "contact": ("Contact person", "संपर्क व्यक्ति"),
    "area": ("City / area", "शहर / क्षेत्र"),
    "phone": ("Phone", "फ़ोन"),
    "tries": ("Tries", "कोशिश"),
    "result": ("Result", "नतीजा"),
    "next": ("Next call", "अगली कॉल"),
    "notes": ("Notes", "नोट्स"),
    "need": ("Hing need / month", "हींग की ज़रूरत / महीना"),
    "called": ("Called", "कॉल किया"),
    "r_int": ("Interested", "इच्छुक"),
    "r_sample": ("Wants sample / rates", "सैंपल / रेट चाहिए"),
    "r_cb": ("Call back", "दोबारा कॉल"),
    "r_na": ("No answer / busy", "जवाब नहीं / व्यस्त"),
    "r_ni": ("Not interested", "रुचि नहीं"),
    "r_wn": ("Wrong number", "गलत नंबर"),
    "howto": ("Tick a box for every try. After talking, tick one result and write the next call date.",
              "हर कोशिश पर एक बॉक्स टिक करें। बात होने पर एक नतीजा टिक करें और अगली कॉल की तारीख लिखें।"),
    "return": ("Hand this sheet back after calling.", "कॉल करने के बाद यह शीट वापस करें।"),
    "rating": ("Google rating", "गूगल रेटिंग"),
    "reviews": ("reviews", "रिव्यू"),
    "last": ("Last call", "पिछली कॉल"),
    "never": ("Not called yet", "अभी कॉल नहीं हुई"),
    "page": ("Page", "पेज"),
    "of": ("of", "में से"),
    "continued": ("continued", "जारी"),
    "address": ("Address", "पता"),
    "also": ("Also", "अन्य नंबर"),
    "whatsapp": ("WhatsApp", "व्हाट्सऐप"),
    "kg": ("kg", "किलो"),
    "best": ("Best leads first in each category.", "हर कैटेगरी में सबसे अच्छी लीड पहले।"),
    "grade": ("Grade", "ग्रेड"),
    "today_title": ("Today's calls", "आज की कॉल"),
    "win_m": ("call 10–11 am", "सुबह 10–11 कॉल"),
    "win_a": ("call 3–5:30 pm", "दोपहर 3–5:30 कॉल"),
    "first": ("first call", "पहली कॉल"),
    "why": ("Why call", "कॉल क्यों"),
    "when_called": ("Called", "कब"),
    "codes": ("Result codes: I interested · S sample / rates · CB call back · NA no answer / busy · NI not interested · WN wrong number",
              "नतीजा कोड: I इच्छुक · S सैंपल / रेट · CB दोबारा कॉल · NA जवाब नहीं / व्यस्त · NI रुचि नहीं · WN गलत नंबर"),
    "ma_note": ("Tick M (morning) or A (afternoon) for when you called.", "कब कॉल किया: M (सुबह) या A (दोपहर) टिक करें।"),
    "sheet": ("Sheet no.", "शीट नं."),
    "try_of": ("Try {n} of {m}", "कोशिश {n} / {m}"),
    "new_lead": ("New — first call", "नई — पहली कॉल"),
    "due_fu": ("Follow-up due", "फ़ॉलो-अप"),
    "plan_note": ("Filled boxes = tries already made. Tick the next box for each try today.",
                  "भरे बॉक्स = पिछली कोशिशें। आज की हर कोशिश पर अगला बॉक्स टिक करें।"),
}
RESULTS = ("r_int", "r_sample", "r_cb", "r_na", "r_ni", "r_wn")


def esc(s):
    return _html.escape(str(s if s is not None else ""))


class _T:
    def __init__(self, lang):
        self.lang = lang if lang in LANGS else "en"

    def __call__(self, key, stacked=False, **fmt):
        en, hi = WORDS[key]
        if fmt:
            en, hi = en.format(**fmt), hi.format(**fmt)
        if self.lang == "en":
            return esc(en)
        if self.lang == "hi":
            return f'<span class="hi">{esc(hi)}</span>'
        if stacked:
            return f'{esc(en)}<span class="hi sub">{esc(hi)}</span>'
        return f'{esc(en)} · <span class="hi">{esc(hi)}</span>'

    def reason(self, seg):
        en, hi = REASON.get(seg or "other", REASON["other"])
        if self.lang == "en":
            return esc(en)
        if self.lang == "hi":
            return f'<span class="hi">{esc(hi)}</span>'
        return f'{esc(en)} <span class="hi">· {esc(hi)}</span>'

    def res(self, key):
        return self(key, stacked=True) if self.lang == "both" else self(key)

    def seg(self, key):
        en = (SEGMENTS.get(key) or {}).get("label") or key or "Other"
        hi = SEG_HI.get(key, "अन्य")
        if self.lang == "en":
            return esc(en)
        if self.lang == "hi":
            return f'<span class="hi">{esc(hi)}</span>'
        return f'{esc(en)} <span class="hi sub-inline">· {esc(hi)}</span>'


def _phone(p, kind=None):
    """Easy to read and dial from India: 98100 12345 / 0612 234 5678; international numbers keep +code."""
    if not p:
        return ""
    if p.startswith("+91"):
        d = p[3:]
        if len(d) == 10 and d[0] in "6789" and kind != "landline":
            return f"{d[:5]} {d[5:]}"
        try:
            import phonenumbers as pn
            return pn.format_number(pn.parse(p, None), pn.PhoneNumberFormat.NATIONAL).replace("-", " ")
        except Exception:   # no library: metro codes have 2 digits (011 Delhi, 022 Mumbai…), most others 3
            if len(d) == 10:
                k = 2 if d[:2] in ("11", "20", "22", "33", "40", "44", "79", "80") else 3
                return f"0{d[:k]} {d[k:k + 4 if k == 2 else k + 3]} {d[k + 4 if k == 2 else k + 3:]}"
            return "0" + d
    return display_phone(p)


def _main_phone(r):
    if r.get("phone"):
        return _phone(r["phone"], r.get("phone_type"))
    return _phone(r.get("phone2") or r.get("whatsapp"))


def _date(s, lang):
    """28 Nov 2026 (English) or 28-11-2026 (Hindi)."""
    try:
        d = datetime.strptime(str(s)[:10], "%Y-%m-%d")
    except Exception:
        return str(s or "")[:10]
    return d.strftime("%d-%m-%Y") if lang == "hi" else d.strftime("%d %b %Y")


def _short_city(r, multi_state):
    city = (r.get("city") or "").strip()
    if not city:
        return ""
    st = (r.get("state") or "").strip()
    if multi_state and st and st.lower() not in city.lower() and (r.get("country") or "India") == "India":
        return f"{city}, {st}"
    if (r.get("country") or "India") != "India":
        return f"{city}, {r['country']}"
    return city


def _locality(r):
    """The part of the address just before the city — e.g. 'Khari Baoli' — helps a caller say where they are calling."""
    addr, city = (r.get("address") or ""), (r.get("city") or "")
    if not addr or not city:
        return ""
    parts = [p.strip() for p in addr.split(",") if p.strip()]
    for i, p in enumerate(parts):
        if city.lower() in p.lower() and i > 0:
            cand = parts[i - 1]
            if not re.search(r"\d{3,}|^(shop|plot|no\.?|h\.?no|gali|flat|floor|building|bldg|near|opp)\b", cand, re.I) and len(cand) <= 32:
                return cand
            return ""
    return ""


def select_leads(where, vals, order):
    """The leads to print: the Leads page's filters/ticks, minus ones nobody should call."""
    rows = db.q(f"""SELECT * FROM leads WHERE {where} AND do_not_contact=0 AND coalesce(plan_status,'')!='stopped'
                    AND (grade IN ('A','B','C') OR plan_grade IS NOT NULL OR coalesce(tags,'') LIKE '%enquiry%' OR last_contacted_at IS NOT NULL) AND stage NOT IN ({",".join("?" * len(SKIP_STAGES))}) {order}""", vals + list(SKIP_STAGES))
    return _with_last(rows)


def _with_last(rows):
    callable_rows = [r for r in rows if (r.get("phone") or r.get("phone2") or r.get("whatsapp"))]
    left_out = len(rows) - len(callable_rows)
    # last call outcome / note per lead, for the detailed sheet
    if callable_rows:
        ids = [r["id"] for r in callable_rows]
        last = {}
        for i in range(0, len(ids), 500):
            chunk = ids[i:i + 500]
            for a in db.q(f"""SELECT lead_id, outcome, body, created_at FROM activities WHERE type='call' AND lead_id IN ({",".join("?" * len(chunk))})
                              ORDER BY created_at DESC""", chunk):
                last.setdefault(a["lead_id"], a)
        for r in callable_rows:
            r["_last"] = last.get(r["id"])
    return callable_rows, left_out


def select_today(where, vals, callers=1, per_caller=30):
    """Today's calls: every follow-up that is due (or late) first, then fresh leads to start, best first —
    up to `per_caller` leads for each caller. Fresh leads come from the Leads page filters (all leads if none)."""
    end = datetime.now().strftime("%Y-%m-%d 23:59:59")
    base = f"do_not_contact=0 AND coalesce(plan_status,'')!='stopped' AND (grade IN ('A','B','C') OR plan_grade IS NOT NULL OR coalesce(tags,'') LIKE '%enquiry%' OR last_contacted_at IS NOT NULL) AND stage NOT IN ({','.join('?' * len(SKIP_STAGES))})"
    due = db.q(f"""SELECT * FROM leads WHERE {base} AND next_followup_at IS NOT NULL AND next_followup_at<=?
                   ORDER BY next_followup_at, score DESC""", list(SKIP_STAGES) + [end])
    room = max(0, max(1, callers) * max(1, per_caller) - len(due))
    fresh = db.q(f"""SELECT * FROM leads WHERE {where} AND {base} AND last_contacted_at IS NULL AND next_followup_at IS NULL
                     ORDER BY CASE grade WHEN 'A' THEN 0 WHEN 'B' THEN 1 ELSE 2 END, score DESC, id LIMIT ?""", vals + list(SKIP_STAGES) + [room * 2 + 20]) if room else []
    for r in due:
        r["_due"] = True
    rows, left = _with_last(due)
    fresh_ok, left2 = _with_last(fresh)
    return rows + fresh_ok[:room], left + left2


def _rank(r):
    g = callplan.plan_grade(r) or r.get("grade") or "C"
    return (0 if r.get("_due") else 1, {"A": 0, "B": 1, "C": 2}.get(g, 3), -(r.get("score") or 0), r.get("name") or "")


def ordered_for_caller(rows):
    """The exact order the leads are printed in (category by category), so results can be typed back in that order."""
    return [r for _, g in _grouped(rows) for r in g]


def split_between(rows, callers):
    """Share leads out fairly: inside each category, best lead to caller 1, next to caller 2, … so everyone gets a similar mix."""
    callers = [c for c in callers if c] or [""]
    out = {c: [] for c in callers}
    by_seg = {}
    for r in rows:
        by_seg.setdefault(r.get("segment") or "other", []).append(r)
    for seg_rows in sorted(by_seg.values(), key=len, reverse=True):
        seg_rows.sort(key=_rank)
        # each category starts with whoever has the fewest leads so far, so totals stay even
        order = sorted(callers, key=lambda c: (len(out[c]), callers.index(c)))
        for i, r in enumerate(seg_rows):
            out[order[i % len(order)]].append(r)
    return out


def _grouped(rows):
    order = list(SEGMENTS.keys())
    groups = {}
    for r in rows:
        groups.setdefault(r.get("segment") or "other", []).append(r)
    for g in groups.values():   # due follow-ups first, then best score
        g.sort(key=_rank)
    return sorted(groups.items(), key=lambda kv: order.index(kv[0]) if kv[0] in order else 999)


# ------------------------------------------------------------------ rendering
CSS = """
@page { size: A4 %(orient)s; margin: 11mm 10mm 13mm 10mm; }
* { box-sizing: border-box; }
html { -webkit-print-color-adjust: exact; print-color-adjust: exact; }
body { margin: 0; font: 10pt/1.3 "Segoe UI", "Noto Sans", Arial, "Nirmala UI", "Noto Sans Devanagari", "Mangal", sans-serif; color: #111; }
.hi { font-family: "Nirmala UI", "Noto Sans Devanagari", "Mangal", "Segoe UI", sans-serif; }
.sub { display: block; font-size: .82em; font-weight: 500; color: #444; }
.sub-inline { font-weight: 600; color: #444; }
.caller-block { break-before: page; }
.caller-block:first-child { break-before: auto; }
.cover { border: 1.6pt solid #111; border-radius: 6pt; padding: 8pt 11pt; margin-bottom: 9pt; display: flex; gap: 14pt; align-items: stretch; }
.cover .t { font-size: 17pt; font-weight: 800; letter-spacing: -.2pt; line-height: 1.1; }
.cover .co { font-size: 10pt; color: #333; margin-top: 2pt; }
.cover .who { flex: 1; }
.cover .blank { display: inline-block; min-width: 150pt; border-bottom: 1pt solid #111; height: 13pt; vertical-align: bottom; font-weight: 700; padding: 0 3pt; }
.cover .meta { font-size: 9.5pt; margin-top: 6pt; display: flex; gap: 18pt; flex-wrap: wrap; }
.cover .cats { font-size: 8.6pt; color: #333; margin-top: 5pt; }
.cover .howto { width: 34%%; border-left: 1pt solid #bbb; padding-left: 11pt; font-size: 8.6pt; color: #222; display: flex; flex-direction: column; justify-content: center; gap: 4pt; }
.cat { break-after: avoid; display: flex; align-items: baseline; gap: 8pt; background: #1d1a17; color: #fff; padding: 4pt 8pt; border-radius: 4pt; margin: 10pt 0 0; font-weight: 750; font-size: 11pt; }
.cat .n { margin-left: auto; font-weight: 600; font-size: 9pt; opacity: .85; }
.cat .sub-inline { color: #ddd; }
table { width: 100%%; border-collapse: collapse; table-layout: fixed; }
td, th { overflow-wrap: anywhere; }
thead { display: table-header-group; }
tr { break-inside: avoid; }
th { text-align: left; font-size: 7.8pt; font-weight: 700; text-transform: none; color: #333; border-bottom: 1.2pt solid #111; padding: 4pt 4pt 3pt; vertical-align: bottom; }
th .sub { font-size: .9em; }
td { border-bottom: .6pt solid #9a9a9a; padding: 4pt 4pt; vertical-align: top; }
tbody tr:nth-child(even) td { background: #f4f4f2; }
.num { width: 18pt; color: #555; font-variant-numeric: tabular-nums; text-align: right; padding-right: 6pt; }
.nm { font-weight: 700; font-size: 10pt; line-height: 1.2; }
.cp { font-size: 8.4pt; color: #333; margin-top: 1pt; }
.ph { font-family: "Consolas", "DejaVu Sans Mono", "Courier New", monospace; font-weight: 700; font-size: 10.5pt; white-space: nowrap; letter-spacing: .2pt; }
.ph2 { font-family: "Consolas", "DejaVu Sans Mono", monospace; font-size: 8.6pt; color: #333; white-space: nowrap; }
.muted { color: #555; }
.bx { display: inline-block; width: 9pt; height: 9pt; border: 1pt solid #111; border-radius: 1.5pt; background: #fff; vertical-align: -1.5pt; }
.tries { white-space: nowrap; }
.tries .bx { width: 9pt; height: 9pt; margin-right: 1.5pt; }
.bx.done { background: #222; }
.pl { font-size: 7pt; color: #444; margin-top: 2pt; line-height: 1.15; }
.ma { font-size: 7pt; color: #333; margin-top: 2pt; white-space: nowrap; }
.ma .bx { width: 8pt; height: 8pt; margin: 0 3pt 0 1pt; }
.why { font-size: 7.6pt; color: #333; font-style: italic; margin-top: 2pt; }
.codebox { border: 1pt solid #111; border-radius: 2pt; height: 14pt; width: 26pt; background: #fff; }
.sheetno { display: inline-block; border: 1.4pt solid #111; border-radius: 4pt; padding: 1pt 6pt; font-weight: 800; font-size: 12pt; margin-left: 8pt; vertical-align: 3pt; }
.res { display: grid; grid-template-columns: 1fr 1fr; gap: 2pt 6pt; font-size: 7.6pt; line-height: 1.15; }
.res span { white-space: nowrap; display: flex; align-items: flex-start; }
.res em { font-style: normal; }
.res.stk span { white-space: normal; }
.res.stk .sub { font-size: .92em; line-height: 1.1; }
.res.stk .bx { margin-top: 1pt; flex: none; }
.res .bx { margin-right: 2.5pt; }
.line { border-bottom: .8pt solid #777; height: 13pt; }
.datebox { font-size: 8pt; color: #666; white-space: nowrap; }
.foot { margin-top: 8pt; font-size: 8pt; color: #444; text-align: right; }
/* detailed */
.card { border: 1pt solid #888; border-radius: 4pt; margin-top: 6pt; display: flex; break-inside: avoid; }
.card .info { flex: 1; padding: 6pt 8pt; }
.card .call { width: 40%%; border-left: 1pt dashed #888; padding: 5pt 8pt; display: flex; flex-direction: column; gap: 3pt; font-size: 8.4pt; }
.card .head { display: flex; gap: 6pt; align-items: baseline; }
.card .head .nm { font-size: 11.5pt; }
.badge { display: inline-block; border: 1pt solid #111; border-radius: 3pt; padding: 0 3pt; font-weight: 800; font-size: 8pt; }
.kv { display: grid; grid-template-columns: 74pt 1fr; gap: 1.5pt 6pt; margin-top: 4pt; font-size: 8.6pt; }
.kv b { font-weight: 600; color: #444; }
.call .lbl { font-weight: 700; color: #333; }
.call .pair { display: flex; align-items: center; gap: 8pt; }
.call .pair .lbl { min-width: 62pt; }
.kv b .sub, .call .lbl .sub { font-weight: 500; }
.call .lines .line { height: 12pt; }
"""


def _cover(t, caller, rows, company, fmt, sheet_no=None, today=False):
    cats = _grouped(rows)
    cat_line = " &nbsp;·&nbsp; ".join(f"{t.seg(k)} <b>{len(v)}</b>" for k, v in cats)
    n = len(rows)
    return f"""<div class="cover"><div class="who">
      <div class="t">{t('today_title' if today else 'title')}{f'<span class="sheetno">{t("sheet")} {sheet_no}</span>' if sheet_no else ''}</div><div class="co">{esc(company)}</div>
      <div class="meta"><span>{t('caller')}: <span class="blank">{esc(caller)}</span></span>
        <span>{t('date')}: <span class="blank" style="min-width:80pt">{esc(_date(datetime.now().strftime('%Y-%m-%d'), t.lang))}</span></span>
        <span><b>{n}</b> {t('leads' if n != 1 else 'lead')}</span></div>
      <div class="cats">{cat_line}</div></div>
      <div class="howto"><div>{t('codes') if fmt == 'minimal' else t('howto')}</div><div>{t('ma_note')} {t('plan_note') if fmt != 'minimal' else ''}</div><div class="muted">{t('best')} {t('return')}</div></div></div>"""


def _results(t):
    return f'<div class="res {"stk" if t.lang == "both" else ""}">' + "".join(f'<span><i class="bx"></i><em>{t.res(k)}</em></span>' for k in RESULTS) + "</div>"


def _plan_of(r):
    g = callplan.plan_grade(r) or "C"
    p = callplan.plans()[g]
    resting = r.get("plan_status") == "resting"
    return g, p, (len(p["retry"]) if resting else p["tries"])


def _tries(r=None, ma=True):
    """One box per try in this lead's plan (A 6, B 4, C 2); tries already made are filled in. M / A = when called."""
    r = r or {}
    g, p, total = _plan_of(r)
    talking = r.get("last_contacted_at") and not (r.get("call_attempts") or 0) and r.get("plan_status") != "resting"
    done = 0 if talking else min(total, r.get("call_attempts") or 0)
    boxes = 1 if talking else total
    html = '<div class="tries">' + "".join(f'<i class="bx{" done" if i < done else ""}"></i>' for i in range(boxes)) + "</div>"
    if ma:
        html += '<div class="ma">M <i class="bx"></i> A <i class="bx"></i></div>'
    return html


def _window(r):
    """Which window this lead should be called in today: its due time, or the first step of its grade's plan."""
    due = r.get("next_followup_at")
    if due:
        try:
            return "M" if int(str(due)[11:13]) < 13 else "A"
        except ValueError:
            pass
    return callplan.first_window(r)


def _where_in_plan(t, r):
    """A short line: 'A · first call · call 10–11 am', 'B · try 3 of 4 · call 3–5:30 pm', 'Follow-up due'."""
    g, p, total = _plan_of(r)
    n = r.get("call_attempts") or 0
    win = t("win_m" if _window(r) == "M" else "win_a")
    if not r.get("last_contacted_at"):
        return f"<b>{g}</b> · {t('first')} · {win}"
    if n or r.get("plan_status") == "resting":
        return f"<b>{g}</b> · {t('try_of', n=min(n + 1, total), m=total)} · {win}"
    return f"{t('due_fu')} · {win}" if r.get("_due") else win


def _standard(t, groups, multi_state):
    out, i = [], 0
    head = f"""<colgroup><col style="width:3%"><col style="width:23%"><col style="width:12%"><col style="width:12%"><col style="width:9%">
      <col style="width:{24 if t.lang == 'both' else 21}%"><col style="width:6.5%"><col></colgroup>
      <thead><tr><th class="num">#</th><th>{t('business', True)}</th><th>{t('area', True)}</th>
      <th>{t('phone', True)}</th><th>{t('tries', True)}</th><th>{t('result', True)}</th>
      <th>{t('next', True)}</th><th>{t('notes', True)}</th></tr></thead>"""
    for seg, rows in groups:
        out.append(f'<div class="cat">{t.seg(seg)}<span class="n">{len(rows)}</span></div><table>{head}<tbody>')
        for r in rows:
            i += 1
            alt = r.get("phone2") or (r.get("whatsapp") if r.get("whatsapp") and r.get("whatsapp") != r.get("phone") else "")
            loc = _locality(r)
            who = " · ".join(x for x in [r.get("contact_person"), r.get("designation")] if x)
            out.append(f"""<tr><td class="num">{i}</td>
              <td><div class="nm">{esc(r.get('name'))}</div>{f'<div class="cp">{esc(who)}</div>' if who else ''}<div class="why">{t.reason(r.get('segment'))}</div></td>
              <td>{esc(_short_city(r, multi_state))}{f'<div class="cp">{esc(loc)}</div>' if loc else ''}</td>
              <td><div class="ph">{esc(_main_phone(r))}</div>{f'<div class="ph2">{esc(_phone(alt))}</div>' if alt and r.get('phone') else ''}</td>
              <td>{_tries(r)}<div class="pl">{_where_in_plan(t, r)}</div></td><td>{_results(t)}</td><td><div class="datebox">__ / __</div></td><td><div class="line"></div><div class="line"></div></td></tr>""")
        out.append("</tbody></table>")
    return "".join(out)


def _minimal(t, groups, multi_state):
    out, i = [], 0
    head = f"""<colgroup><col style="width:5%"><col style="width:33%"><col style="width:17%"><col style="width:16%"><col style="width:12%"><col style="width:7%"><col></colgroup>
      <thead><tr><th class="num">#</th><th>{t('business', True)}</th><th>{t('area', True)}</th>
      <th>{t('phone', True)}</th><th>{t('when_called', True)}</th><th>{t('result', True)}</th><th>{t('notes', True)}</th></tr></thead>"""
    for seg, rows in groups:
        out.append(f'<div class="cat">{t.seg(seg)}<span class="n">{len(rows)}</span></div><table class="min">{head}<tbody>')
        for r in rows:
            i += 1
            out.append(f"""<tr><td class="num">{i}</td><td><div class="nm">{esc(r.get('name'))}</div></td>
              <td>{esc(_short_city(r, multi_state))}</td><td><div class="ph">{esc(_main_phone(r))}</div></td>
              <td><div class="ma" style="margin-top:0">M <i class="bx"></i> A <i class="bx"></i></div><div class="pl">{_where_in_plan(t, r)}</div></td>
              <td><div class="codebox"></div></td><td><div class="line" style="height:11pt"></div></td></tr>""")
        out.append("</tbody></table>")
    return "".join(out)


def _detailed(t, groups, multi_state):
    out, i = [], 0
    L = lambda k: t(k, stacked=True)
    outcome_word = {"interested": "r_int", "sample_requested": "r_sample", "price_asked": "r_sample", "callback": "r_cb",
                    "no_answer": "r_na", "busy": "r_na", "not_interested": "r_ni", "wrong_number": "r_wn"}
    for seg, rows in groups:
        out.append(f'<div class="cat">{t.seg(seg)}<span class="n">{len(rows)}</span></div>')
        for r in rows:
            i += 1
            phones = []
            if r.get("phone"):
                phones.append(_phone(r["phone"], r.get("phone_type")))
            if r.get("phone2"):
                phones.append(_phone(r["phone2"]))
            wa = r.get("whatsapp")
            kv = []
            who = " · ".join(x for x in [r.get("contact_person"), r.get("designation")] if x)
            kv.append((L("why"), f"<b>{t.reason(r.get('segment'))}</b>"))
            if who:
                kv.append((L("contact"), esc(who)))
            kv.append((L("phone"), f'<span class="ph">{esc(phones[0]) if phones else ""}</span>'
                       + (f' &nbsp; <span class="ph2">{esc(" · ".join(phones[1:]))}</span>' if len(phones) > 1 else "")))
            if wa and _phone(wa) not in phones:
                kv.append((L("whatsapp"), f'<span class="ph2">{esc(_phone(wa))}</span>'))
            addr = r.get("address") or _short_city(r, multi_state)
            if addr:
                kv.append((L("address"), esc(addr)))
            if r.get("rating"):
                kv.append((L("rating"), f"★ {r['rating']:.1f}" + (f" · {r['reviews']} {t('reviews')}" if r.get("reviews") else "")))
            extra = [x for x in [r.get("category"), (r.get("website") or "").replace("https://", "").replace("http://", "").rstrip("/"), r.get("email")] if x]
            if extra:
                kv.append(("&nbsp;", esc(" · ".join(extra))[:160]))
            last = r.get("_last")
            if last:
                w = outcome_word.get(last.get("outcome") or "")
                kv.append((L("last"), f"{esc(_date(last.get('created_at'), t.lang))} · {t(w) if w else esc(last.get('outcome') or '')}"
                           + (f" — {esc((last.get('body') or '')[:90])}" if last.get("body") else "")))
            else:
                kv.append((L("last"), f'<span class="muted">{t("never")}</span>'))
            if r.get("monthly_volume_kg"):
                kv.append((L("need"), f"{float(r['monthly_volume_kg']):g} {t('kg')}"))
            if r.get("notes"):
                kv.append((L("notes"), esc(r["notes"][:200])))
            grade = r.get("grade") or ""
            out.append(f"""<div class="card"><div class="info">
                <div class="head"><span class="muted">{i}.</span><span class="nm">{esc(r.get('name'))}</span>{f'<span class="badge">{t("grade")} {esc(grade)}</span>' if grade else ''}</div>
                <div class="kv">{''.join(f'<b>{k}</b><span>{v}</span>' for k, v in kv)}</div></div>
              <div class="call"><div class="pair"><span class="lbl">{L('tries')}</span>{_tries(r, ma=False)}<span class="pl">{_where_in_plan(t, r)}</span><span class="lbl" style="margin-left:auto;min-width:0">{L('next')}</span><span>__ / __</span></div>
                <div class="pair"><span class="lbl">{L('when_called')}</span><span class="ma" style="margin:0">M <i class="bx"></i> A <i class="bx"></i></span></div>
                <div><div class="lbl" style="margin-bottom:2pt">{L('result')}</div>{_results(t)}</div>
                <div class="pair"><span class="lbl">{L('need')}</span><span>________ {t('kg')}</span></div>
                <div class="lines"><span class="lbl">{L('notes')}</span><div class="line"></div><div class="line"></div></div></div></div>""")
    return "".join(out)


def build_html(rows, fmt="standard", lang="en", callers=None, company="", sheet_ids=None, today=False):
    fmt = fmt if fmt in FORMATS else "standard"
    t = _T(lang)
    states = {(r.get("state") or "").strip().lower() for r in rows if r.get("state")}
    multi_state = len(states) > 1
    parts = split_between(rows, callers or [])
    body = []
    for caller, crow in parts.items():
        if not crow and caller:
            continue
        groups = _grouped(crow)
        inner = {"standard": _standard, "minimal": _minimal, "detailed": _detailed}[fmt](t, groups, multi_state)
        body.append(f'<section class="caller-block">{_cover(t, caller, crow, company, fmt, (sheet_ids or {}).get(caller), today)}{inner}</section>')
    orient = "landscape" if fmt == "standard" else "portrait"
    lang_attr = "hi" if lang == "hi" else "en"
    title = f"{WORDS['title'][0]} — {company}"
    return f"""<!doctype html><html lang="{lang_attr}"><head><meta charset="utf-8"><title>{esc(title)}</title>
<style>{CSS % {"orient": orient}}</style></head><body>{''.join(body) or '<p>No leads to print.</p>'}</body></html>"""


def footer_template(lang):
    t = _T(lang)
    return (f'<div style="font-size:7.5pt;color:#555;width:100%;padding:0 10mm;display:flex;font-family:Segoe UI,Noto Sans,Arial,sans-serif">'
            f'<span style="flex:1">{t("title")} · {esc(_date(datetime.now().strftime("%Y-%m-%d"), lang))}</span>'
            f'<span>{t("page")} <span class="pageNumber"></span> / <span class="totalPages"></span></span></div>')


def render_pdf(html_doc, fmt="standard", lang="en"):
    """Turn the sheet into a PDF with the laptop's own Edge / Chrome (a separate hidden window, so a running search is not disturbed)."""
    from playwright.sync_api import sync_playwright
    cfg = db.get_setting("scraper", {}) or {}
    pref = cfg.get("browser_channel") or "auto"
    channels = [pref] if pref not in ("auto", "") else ["msedge", "chrome", None]
    if None not in channels:
        channels.append(None)
    last_err = None
    with sync_playwright() as pw:
        for ch in channels:
            try:
                kw = {"headless": True}
                if ch:
                    kw["channel"] = ch
                browser = pw.chromium.launch(**kw)
            except Exception as e:
                last_err = e
                continue
            try:
                page = browser.new_page()
                page.set_content(html_doc, wait_until="load")
                page.evaluate("document.fonts && document.fonts.ready")
                return page.pdf(format="A4", landscape=(fmt == "standard"), print_background=True, prefer_css_page_size=True,
                                display_header_footer=True, header_template="<span></span>", footer_template=footer_template(lang),
                                margin={"top": "11mm", "bottom": "13mm", "left": "10mm", "right": "10mm"})
            finally:
                browser.close()
    raise RuntimeError(f"Could not open Edge or Chrome to make the PDF ({last_err})")
