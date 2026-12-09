"""Cleaning, normalisation and extraction helpers (phones, emails, websites, GSTIN, cities)."""
import re
from urllib.parse import urlparse

from .library import CITIES, CITY_ALIASES, GST_STATE_CODES, INDIAN_STATES
from .world import COUNTRIES, COUNTRY_ALIASES, GLOBAL_CITIES, INDIA_TRADE_AREAS

try:  # optional, much better international phone parsing (pip install phonenumbers)
    import phonenumbers as _pn
except Exception:  # pragma: no cover
    _pn = None

EMAIL_RE = re.compile(r"[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,24}")
GSTIN_RE = re.compile(r"\b(\d{2})([A-Z]{5}\d{4}[A-Z])([1-9A-Z])Z([0-9A-Z])\b")
PIN_RE = re.compile(r"\b([1-9]\d{2})\s?(\d{3})\b")
# Indian phone numbers: +91 / 0 prefixes, mobile (6-9xxxxxxxxx), landlines with STD codes, 1800 toll-free
PHONE_RE = re.compile(
    r"(?<![\d])(?:\+?91[\s\-.]?|0)?(?:[6-9]\d{4}[\s\-.]?\d{5}|\d{2,4}[\s\-.]?\d{6,8}|1800[\s\-]?\d{3}[\s\-]?\d{4})(?![\d])"
)

JUNK_EMAIL_DOMAINS = {
    "example.com", "domain.com", "email.com", "sentry.io", "wixpress.com", "sentry-next.wixpress.com",
    "yourdomain.com", "mysite.com", "test.com", "godaddy.com", "w3.org", "schema.org", "company.com",
}
JUNK_EMAIL_PREFIXES = ("noreply", "no-reply", "donotreply", "mailer-daemon", "postmaster", "abuse@", "privacy@")
FREE_MAIL = {
    "gmail.com", "yahoo.com", "yahoo.co.in", "yahoo.in", "rediffmail.com", "hotmail.com", "outlook.com",
    "live.com", "ymail.com", "icloud.com", "aol.com", "zoho.com", "zohomail.in", "protonmail.com", "proton.me",
    "msn.com", "rocketmail.com", "in.com", "sify.com", "vsnl.net", "vsnl.com", "bsnl.in", "indiatimes.com",
}
DIRECTORY_DOMAINS = (
    "indiamart.com", "justdial.com", "tradeindia.com", "google.com", "goo.gl", "facebook.com", "instagram.com",
    "twitter.com", "x.com", "linkedin.com", "youtube.com", "zomato.com", "swiggy.com", "sulekha.com",
    "exportersindia.com", "dial4trade.com", "wikipedia.org", "magicpin.in", "tripadvisor", "booking.com",
    "makemytrip.com", "goibibo.com", "agoda.com", "wa.me", "whatsapp.com", "yelp.", "amazon.", "flipkart.com",
    "jiomart.com", "bigbasket.com", "blinkit.com", "dotpe.in", "eazydiner.com", "dineout", "zaubacorp.com",
    "tofler.in", "globallinker.com", "grotal.com", "asklaila.com", "yellowpages", "bing.com", "duckduckgo.com",
    "pinterest.", "blogspot.", "wordpress.com", "business.site", "maps.app.goo.gl", "g.page", "t.me",
)
LEGAL_SUFFIX_RE = re.compile(
    r"\b(pvt|private|ltd|limited|llp|inc|co|company|corp|corporation|the|and|m/s|ms|opc)\b\.?", re.I)

_city_lookup = {c.lower(): c for c, _, _ in CITIES}
_city_lookup.update({k: v for k, v in CITY_ALIASES.items()})
_city_state = {c: s for c, s, _ in CITIES}
_city_country = {c: "India" for c, _, _ in CITIES}
for _label, _c, _r, _country, _t in GLOBAL_CITIES:
    if _c.lower() not in _city_lookup:
        _city_lookup[_c.lower()] = _c
        _city_country[_c] = _country
        _city_state[_c] = _r or None
_country_lookup = {c.lower(): c for c in COUNTRIES}
_country_lookup.update(COUNTRY_ALIASES)
_country_regex = re.compile(r"(?<![A-Za-z])(" + "|".join(sorted((re.escape(k) for k in _country_lookup), key=len, reverse=True)) + r")(?![A-Za-z])", re.I)
# every Indian state's cities (core/india.py), for recognising cities in addresses
from .india import STATES_CITIES  # noqa: E402
# city names that are also common words in Indian addresses / shop names: still searchable, but never "detected"
_AMBIGUOUS = {"nagar", "mandi", "sagar", "puri", "mau", "una", "mahe", "lanka", "lar", "mon", "mul", "pen", "ron",
              "wadi", "wai", "rau", "obra", "anand", "hassan", "banda", "rath", "taki", "loha", "sira", "sandi", "patti",
              "rania", "mundi", "nagla", "arvi", "khair", "kadi", "lahar", "barh", "suri", "tura", "tuni", "akot", "adyar",
              "pali", "dhar", "saran", "sihor", "nagari", "purna", "purwa", "piro", "soro", "rajam", "mansa", "gaya",
              "diu", "shahabad", "ramnagar", "lalganj", "sonepur", "bilaspur", "hamirpur", "pratapgarh", "aurangabad"}
_city_states = {}
for _c, _s, _t in CITIES:
    _city_states.setdefault(_c, set()).add(_s)
for _s, _rows in STATES_CITIES.items():
    for _label, _c, _t in _rows:
        _city_states.setdefault(_c, set()).add(_s)
        _city_state.setdefault(_c, _s)
        _city_country.setdefault(_c, "India")
        if _c.lower() not in _city_lookup and _c.lower() not in _AMBIGUOUS and len(_c) > 3:
            _city_lookup[_c.lower()] = _c
_city_regex = re.compile(r"\b(" + "|".join(sorted((re.escape(k) for k in _city_lookup), key=len, reverse=True)) + r")\b", re.I)
_state_regex = re.compile(r"\b(" + "|".join(re.escape(s) for s in sorted(INDIAN_STATES, key=len, reverse=True)) + r")\b", re.I)


def clean(s):
    if s is None:
        return None
    s = re.sub(r"\s+", " ", str(s)).strip(" \t\r\n,;|")
    return s or None


# ---------------- phones ----------------
_LANDLINE_FMT = re.compile(r"^\s*(?:\+?91[\s\-.]*)?\(?0?(\d{2,4})\)?[\s\-./]+(\d{6,8})\s*$")


def _normalize_india(raw):
    """Return (e164-ish string, type) or (None, None). type: mobile / landline / tollfree.
    A number written as STD-code + subscriber number (e.g. 0731-2456789) is a landline even though
    its 10 digits could look like a mobile."""
    if not raw:
        return None, None
    m = _LANDLINE_FMT.match(str(raw))
    if m and len(m.group(1)) + len(m.group(2)) == 10:
        return "+91" + m.group(1) + m.group(2), "landline"
    d = re.sub(r"\D", "", str(raw))
    if not d:
        return None, None
    if d.startswith("1800") and len(d) in (10, 11):
        return d, "tollfree"
    if d.startswith("0091"):
        d = d[4:]
    if len(d) == 12 and d.startswith("91"):
        d = d[2:]
    elif len(d) == 11 and d.startswith("0"):
        if d[1:3] in ("79", "80"):  # 079 Ahmedabad / 080 Bengaluru landlines (and IndiaMART PNS numbers)
            return "+91" + d[1:], "landline"
        d = d[1:]
    if len(d) != 10:
        return None, None
    if d[0] in "6789":
        if len(set(d)) <= 2:  # 9999999999 style junk
            return None, None
        return "+91" + d, "mobile"
    if d[0] in "12345":
        return "+91" + d, "landline"
    return None, None


def country_info(country):
    return COUNTRIES.get(country or "India") or COUNTRIES.get(_country_lookup.get((country or "").lower(), ""), None)


def _cc_of(digits):
    """Split full international digits into (dialling code, national number) using the known countries."""
    for cc in sorted({v[1] for v in COUNTRIES.values()}, key=len, reverse=True):
        if digits.startswith(cc):
            return cc, digits[len(cc):]
    return None, digits


def _type_from_rules(info, national):
    if not info or not info[4]:
        return "phone"
    return "mobile" if national[:1] in info[4] else "landline"


def normalize_phone(raw, country=None):
    """Normalise a phone number to +<code><number>. Returns (number, type) or (None, None).
    type: mobile / landline / tollfree / phone (unknown). Indian rules are built in; other countries use the
    'phonenumbers' library when installed, otherwise simple dialling-code rules."""
    if not raw:
        return None, None
    raw = str(raw).strip()
    country = canonical_country(country) or "India"
    digits = re.sub(r"\D", "", raw)
    intl = raw.startswith("+") or digits.startswith("00")
    if intl:
        full = digits[2:] if digits.startswith("00") else digits
        if full.startswith("91"):
            return _normalize_india("+" + full)
        if not 8 <= len(full) <= 15:
            return None, None
        if _pn:
            try:
                n = _pn.parse("+" + full, None)
                if not _pn.is_possible_number(n):
                    return None, None
                return _pn.format_number(n, _pn.PhoneNumberFormat.E164), _pn_type(n)
            except Exception:
                return None, None
        cc, nat = _cc_of(full)
        info = next((v for v in COUNTRIES.values() if v[1] == cc), None)
        return "+" + full, _type_from_rules(info, nat)
    if country == "India":
        return _normalize_india(raw)
    info = country_info(country)
    if _pn and info:
        try:
            n = _pn.parse(raw, info[0])
            if _pn.is_possible_number(n):
                return _pn.format_number(n, _pn.PhoneNumberFormat.E164), _pn_type(n)
        except Exception:
            pass
        return None, None
    if not info:
        return None, None
    iso, cc, trunk, lengths, _mob = info
    d = digits
    if cc == "1" and len(d) == 11 and d.startswith("1"):
        d = d[1:]
    elif d.startswith(cc) and len(d) - len(cc) in lengths and len(d) not in lengths:
        d = d[len(cc):]
    elif trunk and d.startswith(trunk) and len(d) - len(trunk) in lengths:
        d = d[len(trunk):]
    if len(d) not in lengths or len(set(d)) <= 2:
        return None, None
    return "+" + cc + d, _type_from_rules(info, d)


def _pn_type(n):
    t = _pn.number_type(n)
    T = _pn.PhoneNumberType
    return {T.MOBILE: "mobile", T.FIXED_LINE: "landline", T.TOLL_FREE: "tollfree"}.get(t, "phone")


def phone_key(p):
    d = re.sub(r"\D", "", p or "")
    return d[-10:] if len(d) >= 10 else None


# international numbers in free text: +44 20 7946 0958 / 0044 ... / (212) 555-1234 / 020 7946 0958
INTL_RE = re.compile(r"(?<![\w+])(?:\+|00)[1-9][\d\s\-().]{6,18}\d(?!\d)")
LOCAL_RE = re.compile(r"(?<![\w+])(?:\(?0\d{1,4}\)?[\s\-.]?\d{2,4}[\s\-.]?\d{3,4}(?:[\s\-.]?\d{1,4})?|\(?[2-9]\d{2}\)?[\s\-.]\d{3}[\s\-.]\d{4}|[3-9]\d{3}[\s\-]\d{4})(?!\d)")


def _phone_candidates(text, country):
    text = text or ""
    country = canonical_country(country) or "India"
    if country == "India":
        for m in INTL_RE.finditer(text):
            if not re.sub(r"\D", "", m.group(0)).lstrip("0").startswith("91"):
                yield m.group(0)
        for m in PHONE_RE.finditer(text):
            yield m.group(0)
        return
    info = country_info(country)
    if _pn and info:
        try:
            for m in _pn.PhoneNumberMatcher(text, info[0]):
                yield m.raw_string
            return
        except Exception:
            pass
    for m in INTL_RE.finditer(text):
        yield m.group(0)
    for m in LOCAL_RE.finditer(text):
        yield m.group(0)


def find_phone_strings(text, country=None):
    """Raw phone strings as written on the page (keeps formatting so landlines can be recognised)."""
    out, seen = [], set()
    for raw in _phone_candidates(text, country):
        p, _ = normalize_phone(raw, country)
        if p and p not in seen:
            seen.add(p)
            out.append(raw.strip())
    return out


def extract_phones(text, country=None):
    out, seen = [], set()
    for raw in _phone_candidates(text, country):
        p, t = normalize_phone(raw, country)
        if p and p not in seen:
            seen.add(p)
            out.append((p, t))
    return out


def display_phone(p):
    if not p:
        return ""
    if p.startswith("+91") and len(p) == 13:
        if p[3] in "6789":
            return f"+91 {p[3:8]} {p[8:]}"
        return f"+91 {p[3:]}"
    if p.startswith("+"):
        if _pn:
            try:
                return _pn.format_number(_pn.parse(p, None), _pn.PhoneNumberFormat.INTERNATIONAL)
            except Exception:
                pass
        cc, nat = _cc_of(p[1:])
        if cc:
            groups = {10: (3, 3), 9: (2, 3), 8: (4,), 7: (3,)}.get(len(nat))
            if groups:
                parts, i = [], 0
                for g in groups:
                    parts.append(nat[i:i + g])
                    i += g
                parts.append(nat[i:])
                nat = " ".join(parts)
            return f"+{cc} {nat}"
    return p


# ---------------- emails ----------------
def valid_email(e):
    if not e:
        return False
    e = e.strip().lower()
    if not EMAIL_RE.fullmatch(e):
        return False
    dom = e.split("@", 1)[1]
    if dom in JUNK_EMAIL_DOMAINS or any(e.startswith(p) for p in JUNK_EMAIL_PREFIXES):
        return False
    if re.search(r"\.(png|jpe?g|gif|webp|svg|css|js)$", e):
        return False
    if re.match(r"^[0-9a-f]{20,}@", e):  # tracking hashes
        return False
    return True


def extract_emails(text):
    out = []
    text = text or ""
    text = re.sub(r"\s*[\[\(\{]\s*at\s*[\]\)\}]\s*", "@", text, flags=re.I)
    text = re.sub(r"\s*[\[\(\{]\s*dot\s*[\]\)\}]\s*", ".", text, flags=re.I)
    for m in EMAIL_RE.finditer(text):
        e = m.group(0).strip(".").lower()
        if valid_email(e) and e not in out:
            out.append(e)
    return out


def rank_emails(emails, domain=None):
    """Best email first: company-domain emails for purchase/sales/info, then others."""
    pref = ["purchase", "procurement", "buying", "buyer", "sourcing", "owner", "director", "md", "ceo", "info",
            "sales", "contact", "enquiry", "inquiry", "admin", "office", "accounts", "support", "hr", "careers", "jobs"]

    def key(e):
        local, dom = e.split("@", 1)
        k = 0 if (domain and dom.endswith(domain)) else (1 if dom not in FREE_MAIL else 2)
        p = next((i for i, w in enumerate(pref) if local.startswith(w)), 10)
        if local.startswith(("hr", "careers", "jobs", "support")):
            p = 30
        return (k, p, len(e))
    return sorted(set(emails), key=key)


# ---------------- websites ----------------
def normalize_url(u):
    u = clean(u)
    if not u:
        return None
    u = u.strip()
    if u.startswith("//"):
        u = "https:" + u
    if not re.match(r"^https?://", u, re.I):
        if " " in u or "." not in u:
            return None
        u = "http://" + u
    return u.rstrip("/")


def domain_of(u):
    u = normalize_url(u)
    if not u:
        return None
    try:
        host = urlparse(u).netloc.lower().split(":")[0]
    except Exception:
        return None
    if host.startswith("www."):
        host = host[4:]
    return host or None


def is_directory_url(u):
    d = domain_of(u) or ""
    return any(x in d for x in DIRECTORY_DOMAINS)


def company_website(u):
    """Return a normalised website only if it is the company's own (not a directory/social link)."""
    u = normalize_url(u)
    if not u or is_directory_url(u):
        return None
    return u


# ---------------- names, places, gst ----------------
def name_key(name):
    n = (name or "").lower()
    n = n.replace("&", " ")
    n = LEGAL_SUFFIX_RE.sub(" ", n)
    n = re.sub(r"[^a-z0-9 ]", " ", n)
    return re.sub(r"\s+", " ", n).strip()


def find_city(text):
    """City named in an address. Addresses end with the city, so the last mention wins; if the address also names
    a state, the last city that belongs to that state wins (e.g. 'Udaipur, Tripura' vs 'Udaipur, Rajasthan')."""
    if not text:
        return None
    found = [_city_lookup[m.group(1).lower()] for m in _city_regex.finditer(text) if not _in_road_name(text, m.end())]
    if not found:
        return None
    state = named_state(text)      # a state named as a state, not inside a road name ("Delhi Road, Meerut")
    if state:
        in_state = [c for c in found if state in _city_states.get(c, ())]
        if in_state:
            return in_state[-1]
    return found[-1]


def find_state_of(city, text=None):
    """State for a known city; when the city name exists in several states, use the address to decide."""
    states = _city_states.get(city) or set()
    if len(states) == 1:
        return next(iter(states))
    st = named_state(text) if text else None
    return st if st in states else _city_state.get(city)


def canonical_country(c):
    if not c:
        return None
    c = str(c).strip()
    return _country_lookup.get(c.lower(), c)


def find_country(text):
    """Country named in an address (last mention wins), e.g. '..., London SW1, United Kingdom'."""
    m = None
    for m in _country_regex.finditer(text or ""):
        pass
    return _country_lookup[m.group(1).lower()] if m else None


def is_place_name(name):
    """True when a 'business' is really a town or state (Google answers some searches with the town's own page)."""
    n = re.sub(r"[^a-z ]", "", (name or "").lower()).strip()
    n = re.sub(r"\s+(city|district|india)$", "", n)
    return bool(n) and (n in _city_lookup or n in {s.lower() for s in INDIAN_STATES})


def city_states(city):
    """States a city name exists in (empty set when unknown)."""
    return _city_states.get(city) or set()


def city_country(city):
    return _city_country.get(city)


def find_state(text, city=None):
    if text:
        m = None
        for m in _state_regex.finditer(text):
            pass
        if m:
            return next(s for s in INDIAN_STATES if s.lower() == m.group(1).lower())
    if city and city in _city_state:
        return _city_state[city]
    return None


# First three digits of an Indian PIN code -> state. Ranges that cross a state border are left out (None).
# (160 is shared by Chandigarh and Mohali in Punjab, so it is left to the state named in the address.)
_PIN3 = [((110, 110), "Delhi"), ((121, 136), "Haryana"), ((140, 159), "Punjab"),
         ((171, 177), "Himachal Pradesh"), ((180, 193), "Jammu and Kashmir"), ((194, 194), "Ladakh"),
         ((201, 243), "Uttar Pradesh"), ((245, 245), "Uttar Pradesh"),
         ((248, 249), "Uttarakhand"), ((250, 261), "Uttar Pradesh"), ((263, 263), "Uttarakhand"),
         ((270, 285), "Uttar Pradesh"), ((301, 345), "Rajasthan"), ((360, 395), "Gujarat"), ((403, 403), "Goa"),
         ((400, 402), "Maharashtra"), ((404, 445), "Maharashtra"), ((450, 488), "Madhya Pradesh"),
         ((490, 497), "Chhattisgarh"), ((500, 509), "Telangana"), ((515, 535), "Andhra Pradesh"),
         ((560, 591), "Karnataka"), ((600, 604), "Tamil Nadu"), ((606, 643), "Tamil Nadu"), ((670, 695), "Kerala"),
         ((700, 736), "West Bengal"), ((737, 737), "Sikkim"), ((741, 743), "West Bengal"),
         ((744, 744), "Andaman and Nicobar Islands"), ((751, 770), "Odisha"), ((781, 788), "Assam"),
         ((790, 792), "Arunachal Pradesh"), ((793, 794), "Meghalaya"), ((795, 795), "Manipur"), ((796, 796), "Mizoram"),
         ((797, 798), "Nagaland"), ((799, 799), "Tripura"), ((800, 813), "Bihar"), ((814, 816), "Jharkhand"),
         ((817, 821), "Bihar"), ((822, 822), "Jharkhand"), ((823, 824), "Bihar"), ((825, 835), "Jharkhand"),
         ((841, 855), "Bihar")]


def pin_state(pin):
    """State of an Indian PIN code, or None when unknown / on a state border range."""
    try:
        n = int(str(pin).strip()[:3])
    except Exception:
        return None
    for (lo, hi), st in _PIN3:
        if lo <= n <= hi:
            return st
    return None


# a state name that is part of a road / gate / highway name ("Old Delhi Road", "Delhi Gate", "Jaipur-Delhi Highway")
_ROADISH = re.compile(r"\s*[-–]?\s*(road|rd|gate|highway|hwy|marg|bypass|expressway|chowk|bhawan|bhavan|colony|"
                      r"nagar|bazar|bazaar|market|mandi|darwaza|wala|wali|vihar|enclave)\b", re.I)


def _in_road_name(text, end):
    """True when the place name ending at `end` is part of a road / gate name: the rest of that address part
    (up to the next comma) has a road word — 'Delhi Road', 'Old Delhi Gurgaon Road', 'Delhi - Rohtak Rd'."""
    stop = text.find(",", end)
    part = text[end:stop if stop >= 0 else end + 40]
    return bool(_ROADISH.search(part))


def named_state(text):
    """The last state named in an address as a state, ignoring road / gate names like 'Old Delhi Road'."""
    found = None
    for m in _state_regex.finditer(text or ""):
        if _in_road_name(text, m.end()):
            continue
        found = next(s for s in INDIAN_STATES if s.lower() == m.group(1).lower())
    return found


def locate(address, city=None):
    """(state, city) where an Indian address really is. A state named in the address (not as part of a road name)
    and the PIN code are used first — when they disagree, the named state wins; then the state of the city named."""
    addr = address or ""
    pin = find_pincode(addr)
    named = named_state(addr)
    st = pin_state(pin) if pin else None
    if named and named != st:
        st = named
    c = find_city(addr)
    if not st and c:
        st = find_state_of(c, addr)
    if c and st and st not in (_city_states.get(c) or {st}):
        c = None          # the city named belongs to another state: don't trust it
    if not st and city:
        st = find_state_of(city)
    return st, c


def looks_indian(address):
    """An address with an Indian PIN code or an Indian state named as a state is in India
    (even when it also has a foreign word, e.g. 'Hong Kong Bazaar, Gurugram, Haryana 122003')."""
    pin = find_pincode(address or "")
    return bool((pin and pin_state(pin)) or named_state(address or ""))


def find_pincode(text):
    m = None
    for m in PIN_RE.finditer(text or ""):
        pass
    return (m.group(1) + m.group(2)) if m else None


def find_gstin(text):
    m = GSTIN_RE.search((text or "").upper())
    if not m:
        return None, None
    return m.group(0), GST_STATE_CODES.get(m.group(1))


def wa_link(phone, text=""):
    from urllib.parse import quote
    if not phone:
        return None
    d = re.sub(r"\D", "", phone)
    if not str(phone).startswith("+"):
        k = phone_key(phone)
        if not k:
            return None
        d = "91" + k
    if len(d) < 8:
        return None
    return f"https://wa.me/{d}" + (f"?text={quote(text)}" if text else "")
