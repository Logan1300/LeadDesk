"""Site-independent extractors. Every scraper turns a page's HTML into lead dicts with these,
so parsing keeps working even when a site changes its CSS classes.

1. JSON-LD (schema.org LocalBusiness / Organization)
2. Embedded JSON in <script> tags (Next.js __NEXT_DATA__, window.__INITIAL_STATE__ ...)
3. "Cards": repeated blocks that each link to one company profile
4. Plain text blocks (for pasted text)
"""
import json
import re
from urllib.parse import urljoin

from bs4 import BeautifulSoup

from core.utils import clean, extract_emails, extract_phones, find_phone_strings, find_city, find_gstin, is_directory_url

NAME_KEYS = ["companyname", "compname", "glusrcompanyname", "organisationname", "organizationname",
             "businessname", "company", "cname", "sellername", "suppliername", "firmname", "storename"]
GENERIC_NAME_KEYS = ["name", "title", "displayname"]
FIELD_KEYS = {
    "phone": ["pns", "pnsno", "pnsnumber", "phone", "phoneno", "phonenumber", "mobile", "mobileno", "mobilenumber",
              "telephone", "contactnumber", "contactno", "landline", "cellno", "callno", "tel", "virtualnumber"],
    "email": ["email", "emailid", "emailaddress", "mail"],
    "city": ["city", "cityname", "glcity", "location", "locality", "companycity"],
    "state": ["state", "statename", "region", "addressregion"],
    "address": ["address", "fulladdress", "addr", "streetaddress", "companyaddress", "compaddress"],
    "website": ["website", "websiteurl", "weburl", "companywebsite", "homepage"],
    "gstin": ["gst", "gstin", "gstno", "gstnumber"],
    "category": ["category", "mcatname", "catname", "businesstype", "natureofbusiness", "primarycategory"],
    "description": ["description", "desc", "about", "aboutus", "companydescription"],
    "product": ["productname", "itemname", "prodname", "product"],
    "rating": ["rating", "ratingvalue", "avgrating", "averagerating", "supplierrating"],
    "reviews": ["reviewcount", "ratingcount", "totalreviews", "noofreviews", "reviews"],
    "profile": ["companyurl", "profileurl", "compurl", "catalogurl", "companylink", "detailurl"],
    "contact_person": ["contactperson", "contactname", "ownername", "ceo", "proprietor"],
    "member_since": ["membersince", "memberyears", "yearofestablishment", "established", "estyear"],
}
_FIELD_LOOKUP = {k: f for f, ks in FIELD_KEYS.items() for k in ks}


def _norm_key(k):
    return re.sub(r"[^a-z]", "", str(k).lower())


def _scalar(v):
    if isinstance(v, (str, int, float)):
        s = clean(str(v))
        return s
    if isinstance(v, dict):
        for k in ("name", "text", "value", "addressLocality", "streetAddress", "url"):
            if k in v and isinstance(v[k], (str, int, float)):
                return clean(str(v[k]))
    if isinstance(v, list) and v and isinstance(v[0], (str, int, float)):
        return clean(", ".join(str(x) for x in v[:3]))
    return None


def _entity_from_dict(d, base_url=""):
    keys = {_norm_key(k): k for k in d.keys()}
    name = None
    for nk in NAME_KEYS:
        if nk in keys:
            name = _scalar(d[keys[nk]])
            if name:
                break
    generic = False
    if not name:
        for nk in GENERIC_NAME_KEYS:
            if nk in keys:
                name = _scalar(d[keys[nk]])
                generic = True
                if name:
                    break
    if not name or len(name) < 2 or len(name) > 140 or name.replace(" ", "").isdigit():
        return None
    rec = {"name": name}
    for nk, orig in keys.items():
        f = _FIELD_LOOKUP.get(nk)
        if not f or f in rec:
            continue
        val = d[orig]
        if f == "address" and isinstance(val, dict):
            parts = [val.get(x) for x in ("streetAddress", "addressLocality", "addressRegion", "postalCode") if val.get(x)]
            s = clean(", ".join(str(p) for p in parts))
            if val.get("addressLocality"):
                rec.setdefault("city", clean(str(val["addressLocality"])))
        else:
            s = _scalar(val)
        if s:
            rec[f] = s
    if rec.get("website") and is_directory_url(rec["website"]):
        rec["profile"] = rec.get("profile") or rec.pop("website")
    if rec.get("profile"):
        rec["profile"] = urljoin(base_url, rec["profile"])
    has_contact = any(rec.get(k) for k in ("phone", "email", "address", "website"))
    if generic and not has_contact:
        return None
    if not generic and not (has_contact or rec.get("city")):
        return None
    if rec.get("phone"):
        rec["phones"] = find_phone_strings(rec["phone"]) or [rec["phone"]]
    return rec


def _walk(obj, base_url, out, depth=0):
    if depth > 14:
        return
    if isinstance(obj, dict):
        e = _entity_from_dict(obj, base_url)
        if e:
            out.append(e)
        for v in obj.values():
            if isinstance(v, (dict, list)):
                _walk(v, base_url, out, depth + 1)
    elif isinstance(obj, list):
        for v in obj[:500]:
            if isinstance(v, (dict, list)):
                _walk(v, base_url, out, depth + 1)


def jsonld_entities(soup, base_url=""):
    out = []
    for s in soup.find_all("script", type="application/ld+json"):
        try:
            data = json.loads(s.string or s.get_text() or "")
        except Exception:
            continue
        stack = data if isinstance(data, list) else [data]
        flat = []
        for item in stack:
            if isinstance(item, dict) and "@graph" in item:
                flat += item["@graph"]
            elif isinstance(item, dict) and item.get("@type") == "ItemList":
                for el in item.get("itemListElement", []):
                    flat.append(el.get("item", el) if isinstance(el, dict) else el)
            else:
                flat.append(item)
        for item in flat:
            if not isinstance(item, dict):
                continue
            t = str(item.get("@type", ""))
            if not any(x in t for x in ("Business", "Organization", "Store", "Restaurant", "Hotel", "Place",
                                        "FoodEstablishment", "LocalBusiness", "Corporation")):
                continue
            rec = {"name": clean(item.get("name"))}
            if not rec["name"]:
                continue
            tel = item.get("telephone")
            if tel:
                rec["phones"] = tel if isinstance(tel, list) else [tel]
            if item.get("email"):
                rec["email"] = str(item["email"]).replace("mailto:", "")
            addr = item.get("address")
            if isinstance(addr, dict):
                rec["address"] = clean(", ".join(str(addr.get(x)) for x in ("streetAddress", "addressLocality", "addressRegion", "postalCode") if addr.get(x)))
                rec["city"] = clean(addr.get("addressLocality"))
                rec["state"] = clean(addr.get("addressRegion"))
            elif isinstance(addr, str):
                rec["address"] = clean(addr)
            url = item.get("url") or item.get("sameAs")
            if isinstance(url, list):
                url = url[0] if url else None
            if url:
                if is_directory_url(url):
                    rec["profile"] = urljoin(base_url, url)
                else:
                    rec["website"] = url
            agg = item.get("aggregateRating") or {}
            if isinstance(agg, dict):
                rec["rating"] = agg.get("ratingValue")
                rec["reviews"] = agg.get("reviewCount") or agg.get("ratingCount")
            if item.get("description"):
                rec["description"] = clean(item["description"])[:500]
            out.append(rec)
    return out


_JSON_ASSIGN = re.compile(r"(?:window\.)?__[A-Z_]+__\s*=\s*({.*?})\s*;?\s*(?:</script>|$|window\.)", re.S)


def script_json_entities(soup, base_url=""):
    out = []
    for s in soup.find_all("script"):
        if s.get("type") == "application/ld+json":
            continue
        txt = s.string or s.get_text() or ""
        if len(txt) < 50 or len(txt) > 8_000_000:
            continue
        candidates = []
        st = txt.strip()
        if s.get("type") == "application/json" or s.get("id") == "__NEXT_DATA__" or st.startswith("{"):
            candidates.append(st)
        else:
            for m in _JSON_ASSIGN.finditer(txt):
                candidates.append(m.group(1))
        for c in candidates:
            try:
                data = json.loads(c)
            except Exception:
                continue
            _walk(data, base_url, out)
    return out


def card_entities(soup, link_regex, base_url="", max_text=1500):
    """Find repeated result cards: the largest ancestor of a profile link that holds only that one profile."""
    rx = re.compile(link_regex, re.I)
    anchors = [a for a in soup.find_all("a", href=True) if rx.search(urljoin(base_url, a["href"]))]
    out, seen = [], set()
    for a in anchors:
        href = urljoin(base_url, a["href"]).split("?")[0].split("#")[0]
        if href in seen:
            continue
        node, best = a, a
        while node.parent is not None and node.parent.name not in ("body", "html", "[document]"):
            parent = node.parent
            links = {urljoin(base_url, x["href"]).split("?")[0].split("#")[0]
                     for x in parent.find_all("a", href=True) if rx.search(urljoin(base_url, x["href"]))}
            if len(links) > 1 or len(parent.get_text(" ", strip=True)) > max_text:
                break
            best = node = parent
        seen.add(href)
        text = best.get_text(" | ", strip=True)
        name = clean(a.get_text(" ", strip=True)) or clean(a.get("title"))
        if not name or len(name) > 120 or len(name) < 2:
            h = best.find(["h2", "h3", "h4", "strong", "b"])
            name = clean(h.get_text(" ", strip=True)) if h else name
        if not name or len(name) > 140:
            continue
        rec = {"name": name, "profile": href, "card_text": text[:max_text]}
        tels = [x["href"].replace("tel:", "") for x in best.find_all("a", href=True) if x["href"].startswith("tel:")]
        rec["phones"] = tels + find_phone_strings(text)
        mails = [x["href"].replace("mailto:", "").split("?")[0] for x in best.find_all("a", href=True) if x["href"].startswith("mailto:")]
        rec["emails"] = mails + extract_emails(text)
        ext = [x["href"] for x in best.find_all("a", href=True) if x["href"].startswith("http") and not is_directory_url(x["href"])]
        if ext:
            rec["website"] = ext[0]
        rec["city"] = find_city(text)
        gst, _ = find_gstin(text)
        if gst:
            rec["gstin"] = gst
        out.append(rec)
    return out


def text_block_entities(text):
    """Pasted text → leads. Each block (separated by blank lines) with a phone or email becomes a lead;
    the first meaningful line is used as the business name."""
    blocks = re.split(r"\n\s*\n", (text or "").replace("\r", ""))
    out = []
    for b in blocks:
        lines = [l.strip() for l in b.split("\n") if l.strip()]
        if not lines:
            continue
        phones = find_phone_strings(b)
        emails = extract_emails(b)
        if not phones and not emails:
            continue
        name = next((l for l in lines if 2 < len(l) < 90 and not re.search(r"\d{5,}|@|https?://", l)), None)
        if not name:
            continue
        out.append({"name": name, "phones": phones, "emails": emails, "address": " ".join(lines[1:4])[:300],
                    "city": find_city(b), "description": b[:400]})
    return out


def merge_entities(*lists):
    """Combine results from several extractors, keeping one record per (name, city)."""
    merged = {}
    for lst in lists:
        for r in lst:
            key = (re.sub(r"[^a-z0-9]", "", (r.get("name") or "").lower()), (r.get("city") or "").lower())
            if not key[0]:
                continue
            if key not in merged:
                # also match on name only if city unknown on either side
                alt = next((k for k in merged if k[0] == key[0] and (not k[1] or not key[1])), None)
                if alt:
                    key = alt
            cur = merged.setdefault(key, {})
            for k, v in r.items():
                if v in (None, "", []):
                    continue
                if k in ("phones", "emails"):
                    cur[k] = list(dict.fromkeys((cur.get(k) or []) + list(v)))
                elif not cur.get(k):
                    cur[k] = v
    return list(merged.values())


def soup_of(html):
    return BeautifulSoup(html or "", "html.parser")


def visible_text(soup, limit=6000):
    for t in soup(["script", "style", "noscript", "svg", "iframe"]):
        t.decompose()
    txt = soup.get_text(" ", strip=True)
    return re.sub(r"\s+", " ", txt)[:limit]
