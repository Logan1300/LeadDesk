"""Offline tests: parsers against saved/synthetic HTML (live sites can't be reached from the build sandbox)."""
import json, os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault("LEADDESK_DB", os.path.join(os.path.dirname(__file__), "_test.db"))
from scrapers.sources import GoogleMaps, IndiaMart, JustDial, TradeIndia, parse_capture
from scrapers.parse import text_block_entities
from scrapers.enrich import analyse_page

MAPS_PLACE = """<html><body><div role="main"><h1 class="DUwDvf">Annapoorna Udupi Restaurant</h1>
<div class="F7nice"><span><span aria-hidden="true">4.4</span></span><span><span aria-label="2,315 reviews">(2,315)</span></span></div>
<button jsaction="pane.rating.category">South Indian restaurant</button>
<button data-item-id="address" aria-label="Address: 12, MG Road, Karol Bagh, New Delhi, Delhi 110005">x</button>
<a data-item-id="authority" href="https://www.annapoornaudupi.in/">annapoornaudupi.in</a>
<button data-item-id="phone:tel:09811122233" aria-label="Phone: 098111 22233">x</button>
</div></body></html>"""

INDIAMART = """<html><body><div id="results">
<div class="card"><a class="cardlinks" href="https://www.indiamart.com/shreeji-namkeen/">Shreeji Namkeen Udyog</a>
<p>Manufacturer of Bikaneri Bhujia, Aloo Bhujia</p><span>Bikaner, Rajasthan</span><span>TrustSEAL Verified</span><span>GST 08ABCDE1234F1Z9</span>
<span class="pns">Call 08048761234</span><span>12 yrs</span></div>
<div class="card"><a href="https://www.indiamart.com/rk-spices-delhi/">R.K. Spices & Masala Co.</a>
<p>Wholesale Trader of hing, jeera</p><span>Khari Baoli, Delhi</span><a href="tel:+919810012345">Call</a></div>
</div>
<script id="__NEXT_DATA__" type="application/json">{"props":{"pageProps":{"results":[{"companyname":"Gupta Pickles Pvt Ltd","city":"Agra","pns":"08045671234","compurl":"https://www.indiamart.com/gupta-pickles/"}]}}}</script>
</body></html>"""

JUSTDIAL = """<html><body>
<div class="resultbox"><a href="https://www.justdial.com/Jaipur/Rajdhani-Caterers-Near-MI-Road/0141PX141-X141-120101_BZDET">Rajdhani Caterers</a>
<div>4.3 | 1,245 Ratings</div><div>MI Road, Jaipur</div><a href="tel:09414012345">Call</a></div>
<div class="resultbox"><a href="https://www.justdial.com/Jaipur/Jain-Bhojnalaya/0141PX141-X141-140101_BZDET">Jain Bhojanalaya</a><div>Johari Bazar, Jaipur</div></div>
<script type="application/ld+json">{"@context":"https://schema.org","@type":"ItemList","itemListElement":[{"@type":"ListItem","item":{"@type":"LocalBusiness","name":"Rajdhani Caterers","telephone":"+91-9414012345","address":{"@type":"PostalAddress","addressLocality":"Jaipur","streetAddress":"MI Road"},"aggregateRating":{"ratingValue":"4.3","reviewCount":"1245"}}}]}</script>
</body></html>"""

SITE = """<html><head><title>Bansal Foods - Namkeen Manufacturer in Indore</title><meta name="description" content="Manufacturers of Ratlami sev and namkeen since 1985"></head>
<body><a href="/contact-us">Contact Us</a><a href="mailto:purchase@bansalfoods.in">Email</a><a href="https://wa.me/919826012345">WhatsApp</a>
<a href="https://www.facebook.com/bansalfoods">fb</a><p>Contact Person: Mr. Rajesh Bansal, Director. Call 0731-2456789. sales [at] bansalfoods [dot] in</p>
<p>GSTIN: 23AAACB1234C1ZQ</p></body></html>"""

PASTE = """Shree Ganesh Masala
Naya Bazar, Delhi 110006
Mobile: 98100 11223

Kumar Hing Bhandar
Hathras, UP
info@kumarhing.com | 09412233445
"""

def test_maps():
    r = GoogleMaps.parse_place(MAPS_PLACE, "https://www.google.com/maps/place/x")
    assert r["name"] == "Annapoorna Udupi Restaurant"
    assert r["category"] == "South Indian restaurant"
    assert r["phones"][0] == "09811122233"
    assert r["website"].startswith("https://www.annapoornaudupi.in")
    assert r["reviews"] == "2315" and r["rating"] == "4.4"
    assert r["city"] == "Delhi"

def test_indiamart():
    recs = IndiaMart().parse_listing(INDIAMART, "https://dir.indiamart.com/search.mp?ss=namkeen")
    names = {r["name"]: r for r in recs}
    assert "Shreeji Namkeen Udyog" in names and "R.K. Spices & Masala Co." in names and "Gupta Pickles Pvt Ltd" in names
    s = names["Shreeji Namkeen Udyog"]
    assert s["city"] == "Bikaner" and s["gstin"] == "08ABCDE1234F1Z9" and s["phones"]
    assert "+919810012345" in names["R.K. Spices & Masala Co."]["phones"] or "+919810012345".endswith(names["R.K. Spices & Masala Co."]["phones"][0][-10:])

def test_justdial():
    recs = JustDial().parse_listing(JUSTDIAL, "https://www.justdial.com/Jaipur/Caterers")
    names = {r["name"]: r for r in recs}
    assert "Rajdhani Caterers" in names and "Jain Bhojanalaya" in names
    assert names["Rajdhani Caterers"]["reviews"] in ("1245", 1245, "1,245")

def test_site():
    r = analyse_page(SITE, "https://bansalfoods.in/")
    assert "purchase@bansalfoods.in" in r["emails"] and "sales@bansalfoods.in" in r["emails"]
    assert r["whatsapp"] == "+919826012345"
    assert "+917312456789" in r["phones"]
    assert r["gstin"] == "23AAACB1234C1ZQ"
    assert "Rajesh Bansal" in r["persons"]
    assert r["socials"].get("facebook")
    assert any("contact-us" in l for l in r["links"])

def test_paste():
    recs = text_block_entities(PASTE)
    assert [r["name"] for r in recs] == ["Shree Ganesh Masala", "Kumar Hing Bhandar"]
    assert recs[1]["emails"] == ["info@kumarhing.com"] and recs[0]["city"] == "Delhi"

def test_capture_dispatch():
    recs, src = parse_capture(JUSTDIAL, "https://www.justdial.com/Jaipur/Caterers")
    assert src == "justdial" and len(recs) == 2

if __name__ == "__main__":
    for n, f in list(globals().items()):
        if n.startswith("test_"):
            f(); print("PASS", n)
