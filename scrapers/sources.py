"""Lead sources: Google Maps, IndiaMART, TradeIndia, JustDial and open web search.

Each source has
  * search(browser, keyword, city, limit)  -> list of raw lead dicts (drives the visible browser)
  * parse_*(html, url)                      -> list of raw lead dicts (pure HTML parsing, also used by the
                                               bookmarklet "capture this page" feature)
"""
import re
import time
from urllib.parse import parse_qs, quote, quote_plus, unquote, urljoin, urlparse
from core import relevance

from core.utils import (looks_indian, clean, extract_emails, extract_phones, find_city, find_country, find_gstin, find_phone_strings,
                        is_directory_url)
from .parse import (card_entities, jsonld_entities, merge_entities, script_json_entities, soup_of,
                    visible_text)

PROFILE_LABELS = [
    "Nature of Business", "Year of Establishment", "Legal Status of Firm", "Annual Turnover",
    "Total Number of Employees", "GST No", "GST Number", "GST", "GSTIN", "Contact Person", "CEO", "Proprietor",
    "Director", "Partner", "Owner", "Business Type", "Company Type", "Established", "Year Established",
    "Import Export Code", "IEC", "Member Since", "Employees", "Turnover", "Address", "Location",
]
_PROFILE_SIGNAL_KEYS = {
    "nature of business": "nature_of_business", "business type": "nature_of_business", "company type": "legal_status",
    "year of establishment": "established", "established": "established", "year established": "established",
    "legal status of firm": "legal_status", "annual turnover": "turnover", "turnover": "turnover",
    "total number of employees": "employees", "employees": "employees", "member since": "member_since",
    "import export code": "iec", "iec": "iec",
}
_PERSON_KEYS = ("contact person", "ceo", "proprietor", "director", "partner", "owner")


def profile_facts(soup):
    """Pull 'Label | Value' pairs that B2B profile pages show (GST, turnover, employees, contact person …)."""
    tokens = [t.strip(" :-") for t in soup.get_text(" | ", strip=True).split(" | ")]
    labels = {l.lower(): l for l in PROFILE_LABELS}
    facts = {}
    for i, t in enumerate(tokens[:-1]):
        tl = t.lower()
        if tl in labels and tl not in facts:
            v = tokens[i + 1].strip()
            if v and v.lower() not in labels and len(v) < 160:
                facts[tl] = v
    rec, signals = {}, {}
    for k, v in facts.items():
        if k in _PROFILE_SIGNAL_KEYS:
            signals[_PROFILE_SIGNAL_KEYS[k]] = v
        elif k in _PERSON_KEYS and not rec.get("contact_person"):
            rec["contact_person"] = re.sub(r"^(mr|mrs|ms|dr|shri|smt)\.?\s+", "", v, flags=re.I)
            rec["designation"] = k.title()
        elif k in ("address", "location") and len(v) > 10:
            rec["address"] = v
        elif k.startswith("gst"):
            rec["gstin"] = v
    text = " ".join(tokens)
    if re.search(r"trust\s?seal", text, re.I):
        signals["trustseal"] = "TrustSEAL verified"
    if re.search(r"verified (exporter|supplier|seller)", text, re.I):
        signals["verified"] = "Verified supplier"
    if "gstin" not in rec:
        g, _ = find_gstin(text)
        if g:
            rec["gstin"] = g
    rec["signals"] = signals
    return rec


def _card_signals(text):
    s = {}
    if re.search(r"trust\s?seal", text, re.I):
        s["trustseal"] = "TrustSEAL verified"
    if re.search(r"verified (exporter|supplier|seller)|\bverified\b", text, re.I):
        s["verified"] = "Verified"
    m = re.search(r"(\d{1,2})\s*(?:yrs?|years?)\b", text, re.I)
    if m:
        s["years_on_platform"] = m.group(0)
    m = re.search(r"(manufacturer|wholesaler|exporter|trader|retailer|distributor|supplier|service provider)", text, re.I)
    if m:
        s["nature_of_business"] = m.group(1).title()
    return s


def _to_lead(rec, source, keyword, city_hint=None, country=None, state_hint=None):
    phones = rec.get("phones") or []
    if rec.get("phone"):
        phones = [rec["phone"]] + phones
    emails = (rec.get("emails") or []) + ([rec["email"]] if rec.get("email") else [])
    card = rec.get("card_text") or ""
    desc = rec.get("description") or rec.get("product") or ""
    if card and not desc:
        desc = card[:400]
    signals = rec.get("signals") or {}
    signals.update(_card_signals(card))
    if rec.get("member_since"):
        signals["member_since"] = rec["member_since"]
    if rec.get("temporarily_closed"):
        signals["temporarily_closed"] = "Temporarily closed"
    return {
        "name": rec.get("name"), "phones": phones, "emails": emails,
        "website": rec.get("website"), "address": rec.get("address"),
        "city": rec.get("city") or find_city(card) or city_hint, "state": rec.get("state") or (state_hint if not rec.get("city") or rec.get("city") == city_hint else None),
        "category": rec.get("category"), "description": desc, "gstin": rec.get("gstin"),
        "rating": rec.get("rating"), "reviews": rec.get("reviews"), "contact_person": rec.get("contact_person"),
        "designation": rec.get("designation"),
        "source_url": rec.get("profile") or rec.get("source_url"), "search_keyword": keyword,
        "signals": signals, "_source": source,
        "country": "India" if looks_indian(rec.get("address")) else
                   (rec.get("country") or find_country(rec.get("address") or "") or country),
    }


# =====================================================================================
# Google Maps
# =====================================================================================
class GoogleMaps:
    key, label = "google_maps", "Google Maps"
    BASE = "https://www.google.com"

    @staticmethod
    def parse_place(html, url=""):
        soup = soup_of(html)
        h1 = soup.find("h1")
        name = clean(h1.get_text(" ", strip=True)) if h1 else None
        if not name or name.lower() in ("results", "google maps"):
            return None
        rec = {"name": name, "source_url": url.split("?")[0] if url else None}
        cat = soup.select_one('button[jsaction*="category"]')
        if cat:
            rec["category"] = clean(cat.get_text(" ", strip=True))
        addr = soup.select_one('[data-item-id="address"]')
        if addr:
            rec["address"] = clean(re.sub(r"^Address:\s*", "", addr.get("aria-label") or addr.get_text(" ", strip=True)))
        phones = []
        for el in soup.select('[data-item-id^="phone:tel:"]'):
            phones.append(el["data-item-id"].split("phone:tel:")[-1])
        for el in soup.select('[aria-label^="Phone:"]'):
            phones.append(el["aria-label"].split(":", 1)[-1])
        rec["phones"] = phones
        site = soup.select_one('a[data-item-id="authority"]')
        if site and site.get("href"):
            href = site["href"]
            if "/url?" in href:
                href = parse_qs(urlparse(href).query).get("q", [href])[0]
            rec["website"] = href
        labels = " ".join(el.get("aria-label", "") for el in soup.select("[aria-label]"))
        m = re.search(r"([0-5](?:\.\d)?)\s+stars?", labels)
        if m:
            rec["rating"] = m.group(1)
        m = re.search(r"([\d,]+)\s+reviews?", labels)
        if m:
            rec["reviews"] = m.group(1).replace(",", "")
        if "rating" not in rec:
            f = soup.select_one("div.F7nice")
            if f:
                t = f.get_text(" ", strip=True)
                m = re.match(r"([0-5]\.\d)", t)
                if m:
                    rec["rating"] = m.group(1)
                m = re.search(r"\(([\d,]+)\)", t)
                if m:
                    rec["reviews"] = m.group(1).replace(",", "")
        rec["city"] = find_city(rec.get("address") or "")
        rec["country"] = find_country(rec.get("address") or "")
        status = soup.get_text(" ", strip=True)[:4000].lower()
        if "permanently closed" in status:
            rec["closed"] = True
        elif "temporarily closed" in status:
            rec["temporarily_closed"] = True
        return rec

    @staticmethod
    def parse_list(html, url=""):
        """Result list cards (used by the bookmarklet and as a fast mode)."""
        soup = soup_of(html)
        out = []
        for a in soup.select('a[href*="/maps/place/"]'):
            name = clean(a.get("aria-label"))
            if not name:
                continue
            card = a.find_parent(attrs={"role": "article"}) or (a.parent.parent if a.parent and a.parent.parent else a)
            text = card.get_text(" | ", strip=True)
            rec = {"name": name, "profile": urljoin("https://www.google.com", a["href"]), "card_text": text,
                   "phones": find_phone_strings(text)}
            m = re.search(r"\b([0-5]\.\d)\s*\|?\s*\(([\d,]+)\)", text)
            if m:
                rec["rating"], rec["reviews"] = m.group(1), m.group(2).replace(",", "")
            w = card.select_one('a[data-value="Website"]')
            if w and w.get("href"):
                rec["website"] = w["href"]
            out.append(rec)
        return out

    def search(self, b, keyword, city, limit):
        q = f"{keyword} in {city}" if city else keyword
        url = f"{self.BASE}/maps/search/{quote(q)}?hl=en"
        if not b.goto(url):
            return []
        b.click_text(["Accept all", "Reject all"])
        try:
            b.page.wait_for_selector('div[role="feed"], h1', timeout=15000)
        except Exception:
            pass
        links, cards = [], {}
        if b.page.query_selector('div[role="feed"]'):
            stale = 0
            while len(links) < limit and stale < 4:
                if b.ctx and b.ctx.cancelled():
                    break
                before = len(links)
                try:   # one call for all cards: link, name and the card's text (it shows the business type)
                    found = b.page.evaluate("""() => [...document.querySelectorAll('div[role="feed"] a[href*="/maps/place/"]')]
                        .map(a => { const c = a.closest('[role="article"]') || a.parentElement;
                                    return [a.href, a.getAttribute('aria-label') || '',
                                            c ? [...c.querySelectorAll('div, span')].filter(e => !e.children.length)
                                                  .map(e => e.textContent.trim()).filter(Boolean).join(' | ') : '']; })""")
                except Exception:
                    found = [[a.get_attribute("href"), a.get_attribute("aria-label") or "", ""]
                             for a in b.page.query_selector_all('div[role="feed"] a[href*="/maps/place/"]')]
                for h, nm, txt in found:
                    h = urljoin(b.page.url, h) if h else None
                    if h and h not in links:
                        links.append(h)
                        cards[h] = (nm, txt)
                end = b.page.query_selector("text=/reached the end of the list/i")
                if end:
                    break
                b.scroll(1, 'div[role="feed"]', 3000)
                stale = stale + 1 if len(links) == before else 0
        else:
            one = self.parse_place(b.html(), b.page.url)  # the query matched a single place
            return [one] if one else []

        links = links[:limit]
        b.log(f"  found {len(links)} places, opening each for phone / website…")
        out = []
        deep = b.cfg.get("maps_open_each_place", True)
        if not deep:
            return self.parse_list(b.html(), b.page.url)[:limit]
        # Skip what needs no opening: places already in your list, and places whose card shows another trade
        todo, known, other = [], 0, []
        for h in links:
            nm, txt = cards.get(h, ("", ""))
            lid = b.ctx.known_place(h) if b.ctx and hasattr(b.ctx, "known_place") else None
            if lid:
                b.ctx.found_again(lid)
                known += 1
                continue
            cat = relevance.card_category(txt, nm)
            if cat and relevance.judge(nm, cat)[0] == "not":
                other.append(f"{nm} ({cat})")
                if b.ctx and hasattr(b.ctx, "skipped"):
                    b.ctx.skipped += 1
                continue
            todo.append(h)
        if known or other:
            b.log(f"  skipped {known} already in your list" + (f", {len(other)} not food businesses: "
                  + "; ".join(other[:6]) + ("…" if len(other) > 6 else "") if other else ""))
        for i, h in enumerate(todo):
            if b.ctx and b.ctx.cancelled():
                break
            if not b.goto(h, idle=False):
                continue
            try:
                b.page.wait_for_selector("h1", timeout=10000)
                # phone / address arrive a moment after the name; wait for them, not for the whole page
                b.page.wait_for_selector('[data-item-id^="phone:tel:"], [data-item-id="address"]', timeout=3000)
                b.page.wait_for_timeout(400)
            except Exception:
                pass
            rec = self.parse_place(b.html(), h)
            if rec and rec.get("closed"):
                b.log(f"  ↷ skipped {rec['name']} (permanently closed)")
            elif rec:
                out.append(rec)
                if b.ctx:
                    b.ctx.emit(_to_lead(rec, self.key, keyword, *b.hint(city)))
            b.pause(0.8, 1.8)
        return []  # leads were emitted one by one

    def parse_capture(self, html, url):
        if "/maps/place/" in url:
            r = self.parse_place(html, url)
            return [r] if r else []
        return self.parse_list(html, url)


# =====================================================================================
# IndiaMART
# =====================================================================================
class IndiaMart:
    key, label = "indiamart", "IndiaMART"
    BASE = "https://dir.indiamart.com"
    PROFILE_RX = r"^https?://(?:www\.|m\.)?indiamart\.com/(?!proddetail|search|impcat|isearch|city|products?|seller|buyer|help|news)[a-z0-9][a-z0-9\-]{2,}/?(?:index\.html|profile\.html|aboutus\.html)?$"

    def parse_listing(self, html, url=""):
        soup = soup_of(html)
        a = script_json_entities(soup, url)
        b = jsonld_entities(soup, url)
        c = card_entities(soup, self.PROFILE_RX, url or "https://dir.indiamart.com/")
        for r in c:  # supplier rating on the card, e.g. "4.2 ★ (125)"
            m = re.search(r"\b([1-5]\.\d)\s*★?\s*/?\s*5?\s*\((\d[\d,]*)\)", r.get("card_text", ""))
            if m:
                r["rating"], r["reviews"] = m.group(1), m.group(2).replace(",", "")
        return merge_entities(c, a, b)

    def parse_profile(self, html, url=""):
        soup = soup_of(html)
        rec = profile_facts(soup)
        ld = jsonld_entities(soup, url)
        if ld:
            for k, v in ld[0].items():
                rec.setdefault(k, v)
        text = soup.get_text(" ", strip=True)
        rec["phones"] = find_phone_strings(text)[:3]
        rec["emails"] = extract_emails(text)
        ext = [x["href"] for x in soup.find_all("a", href=True) if x["href"].startswith("http") and not is_directory_url(x["href"])]
        if ext:
            rec["website"] = ext[0]
        return rec

    def search(self, b, keyword, city, limit):
        url = f"{self.BASE}/search.mp?ss={quote_plus(keyword)}" + (f"&cq={quote_plus(city)}" if city else "")
        if not b.goto(url):
            return []
        b.scroll(4)
        for _ in range(3):
            if len(self.parse_listing(b.html(), b.page.url)) >= limit:
                break
            if not b.click_text(["Show more results", "View More", "Load More"]):
                break
            b.pause(1.5, 3)
            b.scroll(2)
        recs = self.parse_listing(b.html(), b.page.url)[:limit]
        return _deep_profiles(b, self, recs, keyword, city)

    def parse_capture(self, html, url):
        if re.match(self.PROFILE_RX, url.split("?")[0]):
            soup = soup_of(html)
            h = soup.find(["h1", "h2"])
            rec = self.parse_profile(html, url)
            rec["name"] = rec.get("name") or (clean(h.get_text(" ", strip=True)) if h else None)
            rec["profile"] = url
            return [rec] if rec.get("name") else []
        return self.parse_listing(html, url)


# =====================================================================================
# TradeIndia
# =====================================================================================
class TradeIndia:
    key, label = "tradeindia", "TradeIndia"
    PROFILE_RX = r"^https?://(?:www\.|m\.)?tradeindia\.com/(?!products|search|seller|buyer|manufacturers|suppliers|tradeshows|company-list|help|about|contact|offers|services|trade-leads)[a-z0-9][a-z0-9\-]{3,}/?$"

    def parse_listing(self, html, url=""):
        soup = soup_of(html)
        a = script_json_entities(soup, url)
        b = jsonld_entities(soup, url)
        c = card_entities(soup, self.PROFILE_RX, url or "https://www.tradeindia.com/")
        return merge_entities(c, a, b)

    parse_profile = IndiaMart.parse_profile

    def search(self, b, keyword, city, limit):
        q = f"{keyword} {city}".strip()
        url = f"https://www.tradeindia.com/search.html?keyword={quote_plus(q)}"
        if not b.goto(url):
            return []
        b.scroll(5)
        recs = self.parse_listing(b.html(), b.page.url)
        if city:  # keep the city ones first
            recs.sort(key=lambda r: 0 if (r.get("city") or "").lower() == city.lower() else 1)
        return _deep_profiles(b, self, recs[:limit], keyword, city)

    def parse_capture(self, html, url):
        return self.parse_listing(html, url)


# =====================================================================================
# JustDial
# =====================================================================================
class JustDial:
    key, label = "justdial", "JustDial"
    PROFILE_RX = r"justdial\.com/.+_BZDET"

    def parse_listing(self, html, url=""):
        soup = soup_of(html)
        a = jsonld_entities(soup, url)
        b = script_json_entities(soup, url)
        c = card_entities(soup, self.PROFILE_RX, url or "https://www.justdial.com/", max_text=1200)
        for r in c:  # JustDial cards often have the rating like "4.2 | 1,234 Ratings"
            m = re.search(r"\b([0-5]\.\d)\s*\|?\s*([\d,]+)\s*Ratings?", r.get("card_text", ""), re.I)
            if m:
                r["rating"], r["reviews"] = m.group(1), m.group(2).replace(",", "")
        return merge_entities(c, a, b)

    def parse_profile(self, html, url=""):
        soup = soup_of(html)
        ld = jsonld_entities(soup, url)
        rec = dict(ld[0]) if ld else {}
        facts = profile_facts(soup)
        for k, v in facts.items():
            rec.setdefault(k, v)
        text = soup.get_text(" ", strip=True)
        rec["phones"] = (rec.get("phones") or []) + find_phone_strings(text)[:3]
        return rec

    def search(self, b, keyword, city, limit):
        city_slug = (city or "India").replace(" ", "-")
        kw_slug = "-".join(w.capitalize() for w in re.split(r"\s+", keyword.strip()))
        url = f"https://www.justdial.com/{quote(city_slug)}/{quote(kw_slug)}"
        if not b.goto(url):
            return []
        b.click_text(["Maybe Later", "Not Now", "Skip"])
        b.scroll(6)
        recs = self.parse_listing(b.html(), b.page.url)[:limit]
        return _deep_profiles(b, self, recs, keyword, city)

    def parse_capture(self, html, url):
        if "_BZDET" in url:
            rec = self.parse_profile(html, url)
            if not rec.get("name"):
                h = soup_of(html).find("h1")
                rec["name"] = clean(h.get_text(" ", strip=True)) if h else None
            rec["profile"] = url
            return [rec] if rec.get("name") else []
        return self.parse_listing(html, url)


def _deep_profiles(b, src, recs, keyword, city):
    """Optionally open each company's profile page for GST / contact person / turnover / phone."""
    deep = b.cfg.get("open_profiles", True)
    max_deep = int(b.cfg.get("max_profiles_per_search", 25))
    if not deep:
        return recs
    out = []
    for i, r in enumerate(recs):
        if b.ctx and b.ctx.cancelled():
            break
        if i < max_deep and (r.get("profile") or "").startswith("http"):
            if b.goto(r["profile"]):
                extra = src.parse_profile(b.html(), r["profile"])
                for k, v in extra.items():
                    if k in ("phones", "emails"):
                        r[k] = list(dict.fromkeys((r.get(k) or []) + list(v or [])))
                    elif k == "signals":
                        r.setdefault("signals", {}).update(v or {})
                    elif v and not r.get(k):
                        r[k] = v
            b.pause()
        if b.ctx:
            b.ctx.emit(_to_lead(r, src.key, keyword, *b.hint(city)))
        out.append(r)
    return []  # emitted one by one


# =====================================================================================
# Open web search (DuckDuckGo HTML, Bing fallback in the browser)
# =====================================================================================
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) "
      "Chrome/130.0 Safari/537.36")


def _ddg(query, n=10):
    import requests
    try:
        r = requests.post("https://html.duckduckgo.com/html/", data={"q": query, "kl": "in-en"},
                          headers={"User-Agent": UA}, timeout=20)
    except Exception:
        return None
    if r.status_code != 200 or "anomaly" in r.text[:5000].lower():
        return None
    soup = soup_of(r.text)
    out = []
    for a in soup.select("a.result__a"):
        href = a.get("href", "")
        if "uddg=" in href:
            href = unquote(parse_qs(urlparse(href).query).get("uddg", [href])[0])
        snippet = a.find_parent(class_="result")
        snip = snippet.select_one(".result__snippet").get_text(" ", strip=True) if snippet and snippet.select_one(".result__snippet") else ""
        out.append({"url": href, "title": a.get_text(" ", strip=True), "snippet": snip})
    return out[:n]


def _bing(b, query, n=10):
    if not b or not b.goto(f"https://www.bing.com/search?q={quote_plus(query)}&setlang=en-IN&cc=IN"):
        return []
    soup = soup_of(b.html())
    out = []
    for li in soup.select("li.b_algo"):
        a = li.select_one("h2 a")
        if not a:
            continue
        p = li.select_one("p")
        out.append({"url": a.get("href"), "title": a.get_text(" ", strip=True), "snippet": p.get_text(" ", strip=True) if p else ""})
    return out[:n]


def web_search(query, b=None, n=10):
    res = _ddg(query, n)
    if res is None or (not res and b):
        res = _bing(b, query, n)
    return res or []


def _title_to_name(title):
    t = re.split(r"\s[\|\-–—:]\s", title or "")[0]
    return clean(t)


class WebSearch:
    key, label = "web", "Web search (company websites)"

    def search(self, b, keyword, city, limit):
        q = f"{keyword} {city} contact".strip()
        results = web_search(q, b, n=min(30, limit + 10))
        out = []
        for r in results:
            if is_directory_url(r["url"]):
                continue
            name = _title_to_name(r["title"])
            if not name or len(name) > 80:
                continue
            txt = f"{r['title']} {r['snippet']}"
            out.append({"name": name, "website": r["url"], "description": r["snippet"],
                        "phones": find_phone_strings(txt), "emails": extract_emails(txt),
                        "city": find_city(txt) or city})
            if len(out) >= limit:
                break
        b.pause(2, 4) if b else time.sleep(2)
        return out


SOURCES = {s.key: s for s in (GoogleMaps(), IndiaMart(), TradeIndia(), JustDial(), WebSearch())}


def parse_capture(html, url):
    """Bookmarklet: decide which parser fits the page the user was looking at."""
    host = urlparse(url).netloc.lower()
    if "google." in host and "/maps" in url:
        src = SOURCES["google_maps"]
    elif "indiamart" in host:
        src = SOURCES["indiamart"]
    elif "tradeindia" in host:
        src = SOURCES["tradeindia"]
    elif "justdial" in host:
        src = SOURCES["justdial"]
    else:
        src = None
    if src:
        recs = src.parse_capture(html, url)
        return [_to_lead(r, src.key, None) for r in recs], src.key
    # Any other site: JSON-LD / embedded JSON / text blocks, or treat the page itself as one company website
    soup = soup_of(html)
    recs = merge_entities(jsonld_entities(soup, url), script_json_entities(soup, url))
    if not recs:
        from .parse import text_block_entities
        recs = text_block_entities(soup.get_text("\n", strip=True))
    if not recs:
        title = soup.title.get_text(" ", strip=True) if soup.title else host
        text = visible_text(soup)
        recs = [{"name": _title_to_name(title) or host, "website": url, "phones": find_phone_strings(text),
                 "emails": extract_emails(text), "city": find_city(text), "description": text[:400]}]
    return [_to_lead(r, "capture", None) for r in recs], "capture"
