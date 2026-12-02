"""Enrichment: visit a lead's own website (homepage + contact/about pages) and pull out
emails, phones, WhatsApp, social links, GSTIN, contact person and a text summary used for scoring
and for personalising emails. Also finds a missing website through web search.
Runs with plain HTTP requests on your laptop — no paid APIs."""
import json
import re
from urllib.parse import urljoin, urlparse

from core import db, scoring
from core.utils import (FREE_MAIL, domain_of, extract_emails, extract_phones, find_city, find_gstin, name_key,
                        normalize_phone, normalize_url, rank_emails, valid_email)
from .parse import jsonld_entities, soup_of, visible_text
from .sources import UA, web_search

CONTACT_HINTS = ("contact", "about", "reach", "enquiry", "inquiry", "connect", "support", "get-in-touch", "company",
                 "who-we-are", "our-story", "team")
SOCIAL = {"facebook.com": "facebook", "instagram.com": "instagram", "linkedin.com": "linkedin",
          "youtube.com": "youtube", "twitter.com": "twitter", "x.com": "twitter"}
PERSON_RX = re.compile(
    r"(?:(?:Mr|Mrs|Ms|Shri|Smt|Dr)\.?\s+([A-Z][a-z]+(?:\s+[A-Z][a-z]+){0,2}))"
    r"|(?:(?:Contact Person|Proprietor|Director|Managing Director|Owner|Founder|CEO|Partner)\s*[:\-–]\s*"
    r"(?:Mr\.?|Mrs\.?|Ms\.?|Shri)?\s*([A-Z][a-z]+(?:\s+[A-Z][a-z]+){0,2}))")


def _get(url, timeout=15):
    import requests
    try:
        r = requests.get(url, headers={"User-Agent": UA, "Accept-Language": "en-IN,en;q=0.9"}, timeout=timeout,
                         allow_redirects=True)
        ctype = r.headers.get("content-type", "")
        if r.status_code >= 400 or ("html" not in ctype and "text" not in ctype):
            return None, r.url if r is not None else url, r.status_code
        r.encoding = r.apparent_encoding if not r.encoding or r.encoding.lower() == "iso-8859-1" else r.encoding
        return r.text, r.url, r.status_code
    except Exception:
        return None, url, 0


def analyse_page(html, url, country=None):
    soup = soup_of(html)
    res = {"emails": [], "phones": [], "ptype": {}, "whatsapp": None, "socials": {}, "links": [], "persons": []}

    def add_phone(p, t):
        if p and p not in res["phones"]:
            res["phones"].append(p)
            res["ptype"].setdefault(p, t)
    for a in soup.find_all("a", href=True):
        h = a["href"].strip()
        hl = h.lower()
        if hl.startswith("mailto:"):
            e = h[7:].split("?")[0].strip().lower()
            if valid_email(e):
                res["emails"].append(e)
        elif hl.startswith("tel:"):
            add_phone(*normalize_phone(h[4:], country))
        elif "wa.me/" in hl or "api.whatsapp.com" in hl or "whatsapp://send" in hl:
            m = re.search(r"(?:wa\.me/|phone=)(\+?\d{10,13})", h)
            if m:
                p, _ = normalize_phone(m.group(1), country)
                res["whatsapp"] = res["whatsapp"] or p
        else:
            for dom, k in SOCIAL.items():
                if dom in hl and k not in res["socials"]:
                    res["socials"][k] = h
            full = urljoin(url, h)
            if urlparse(full).netloc == urlparse(url).netloc:
                label = (a.get_text(" ", strip=True) + " " + h).lower()
                if any(x in label for x in CONTACT_HINTS):
                    res["links"].append(full.split("#")[0])
    ld = jsonld_entities(soup, url)
    for e in ld:
        for p, t in extract_phones(" , ".join(e.get("phones") or []), country):
            add_phone(p, t)
        if e.get("email"):
            res["emails"].append(e["email"].lower())
        if e.get("address"):
            res["address"] = e["address"]
    title = soup.title.get_text(" ", strip=True) if soup.title else ""
    md = soup.find("meta", attrs={"name": "description"})
    res["meta"] = (title + ". " + (md.get("content", "") if md else "")).strip(". ")
    text = visible_text(soup, 20000)
    res["text"] = text
    res["emails"] += extract_emails(text)
    for p, t in extract_phones(text, country):
        add_phone(p, t)
    res["persons"] = [m.group(1) or m.group(2) for m in PERSON_RX.finditer(text)][:5]
    g, st = find_gstin(text)
    res["gstin"] = g
    return res


def crawl_site(website, browser=None, max_pages=4, country=None):
    url = normalize_url(website)
    if not url:
        return None
    html, final, status = _get(url)
    if not html and url.startswith("http://"):
        html, final, status = _get("https://" + url[7:])
    if not html and browser:
        html = browser.fetch_html(url)
        final = url
    if not html:
        return {"ok": False, "status": status}
    agg = analyse_page(html, final, country)
    pages = [final]
    for link in list(dict.fromkeys(agg["links"]))[: max_pages - 1]:
        h2, f2, _ = _get(link)
        if not h2:
            continue
        r = analyse_page(h2, f2, country)
        pages.append(f2)
        for k in ("emails", "phones", "persons"):
            agg[k] += r[k]
        for k, v in r["ptype"].items():
            agg["ptype"].setdefault(k, v)
        agg["socials"] = {**r["socials"], **agg["socials"]}
        agg["whatsapp"] = agg["whatsapp"] or r["whatsapp"]
        agg["gstin"] = agg.get("gstin") or r.get("gstin")
        agg["address"] = agg.get("address") or r.get("address")
        agg["text"] += " " + r["text"][:4000]
    agg["ok"] = True
    agg["final_url"] = final
    agg["pages"] = pages
    agg["domain"] = domain_of(final)
    agg["emails"] = rank_emails(list(dict.fromkeys(agg["emails"])), agg["domain"])
    agg["phones"] = list(dict.fromkeys(agg["phones"]))
    return agg


def mx_ok(domain):
    try:
        import dns.resolver  # optional: pip install dnspython
    except ImportError:
        return None
    try:
        return bool(dns.resolver.resolve(domain, "MX", lifetime=6))
    except Exception:
        return False


def enrich_lead(lead_id, browser=None, log=print):
    lead = db.q("SELECT * FROM leads WHERE id=?", (lead_id,), one=True)
    if not lead:
        return False
    cfg = db.get_setting("scraper", {}) or {}
    if not lead.get("website") and cfg.get("find_websites", True):
        site = find_website(lead, browser)
        if site:
            log(f"  🔎 website found for {lead['name']}: {site}")
            db.update("leads", lead_id, {"website": site, "domain": domain_of(site)})
            lead["website"], lead["domain"] = site, domain_of(site)
    upd = {"enriched_at": db.now()}
    if lead.get("website"):
        r = crawl_site(lead["website"], browser, country=lead.get("country"))
        if r and r.get("ok"):
            emails = r["emails"]
            if emails:
                if not lead.get("email") or lead.get("email_status") == "guessed":
                    upd["email"] = emails[0]
                    upd["email_status"] = "found"
                    if len(emails) > 1:
                        upd["email2"] = emails[1]
                elif not lead.get("email2"):
                    others = [e for e in emails if e != lead["email"]]
                    if others:
                        upd["email2"] = others[0]
            phones = r["phones"]
            ptype = r.get("ptype", {})
            mob = [p for p in phones if ptype.get(p) == "mobile"]
            if not lead.get("phone") and phones:
                best = (mob or phones)[0]
                upd["phone"], upd["phone_type"] = best, ptype.get(best, "landline")
                others = [p for p in phones if p != best]
                if others and not lead.get("phone2"):
                    upd["phone2"] = others[0]
            elif lead.get("phone_type") != "mobile" and mob:
                # prefer a mobile for WhatsApp; keep the old number as second
                upd["phone2"] = lead.get("phone")
                upd["phone"], upd["phone_type"] = mob[0], "mobile"
            elif not lead.get("phone2"):
                others = [p for p in phones if p != lead.get("phone")]
                if others:
                    upd["phone2"] = others[0]
            if r.get("whatsapp"):
                upd["whatsapp"] = r["whatsapp"]
            if r["socials"]:
                s = json.loads(lead.get("socials") or "{}")
                s.update(r["socials"])
                upd["socials"] = json.dumps(s)
            if r.get("gstin") and not lead.get("gstin"):
                upd["gstin"] = r["gstin"]
            if r.get("persons") and not lead.get("contact_person"):
                upd["contact_person"] = r["persons"][0]
            if r.get("address") and not lead.get("address"):
                upd["address"] = r["address"]
                upd["city"] = lead.get("city") or find_city(r["address"])
            upd["site_text"] = (r["meta"] + " | " + r["text"])[:6000]
            if r.get("domain") and r["domain"] != lead.get("domain"):
                upd["domain"] = r["domain"]
            log(f"  ✓ {lead['name']}: {len(emails)} email(s), {len(phones)} phone(s) from {len(r['pages'])} page(s)")
        else:
            log(f"  · {lead['name']}: website not reachable")
    if cfg.get("guess_emails") and not (upd.get("email") or lead.get("email")):
        dom = upd.get("domain") or lead.get("domain")
        if dom and dom not in FREE_MAIL and mx_ok(dom):
            upd["email"] = f"info@{dom}"
            upd["email_status"] = "guessed"
            log(f"  ~ {lead['name']}: guessed info@{dom} (domain accepts mail)")
    upd["updated_at"] = db.now()
    db.update("leads", lead_id, upd)
    scoring.rescore(lead_id)
    return True


def find_website(lead, browser=None):
    q = f"{lead['name']} {lead.get('city') or ''}".strip()
    results = web_search(q, browser, n=8)
    nk = set(w for w in name_key(lead["name"]).split() if len(w) > 2)
    generic = {"hotel", "hotels", "restaurant", "foods", "food", "spices", "masala", "india", "industries",
               "enterprises", "traders", "trading", "products", "caterers", "sweets", "group", "international"}
    distinctive = nk - generic or nk
    from core.utils import company_website
    for r in results:
        site = company_website(r["url"])
        if not site:
            continue
        dom = domain_of(site) or ""
        dom_word = re.sub(r"[^a-z0-9]", "", dom.split(".")[0])
        title = (r.get("title") or "").lower()
        if any(w in dom_word for w in distinctive) or (distinctive and all(w in title for w in distinctive)):
            p = urlparse(site)
            return f"{p.scheme}://{p.netloc}"
    return None
