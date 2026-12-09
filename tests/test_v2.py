"""Offline tests for v2: international phones, reputation scoring, classification, cross-check matching."""
import os, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["LEADDESK_DB"] = os.path.join(tempfile.mkdtemp(), "t.db")
from core.utils import normalize_phone, extract_phones, find_country, wa_link
from core.scoring import reputation, DEFAULT_CONFIG
from core.leads import classify
from scrapers.crosscheck import similarity, best_match
from scrapers.sources import GoogleMaps

RC = DEFAULT_CONFIG["reputation"]


def test_phones():
    assert normalize_phone("98260 55555") == ("+919826055555", "mobile")
    assert normalize_phone("0731-2456789") == ("+917312456789", "landline")
    assert normalize_phone("020 7946 0958", "United Kingdom")[0] == "+442079460958"
    assert normalize_phone("07911 123456", "UK") == ("+447911123456", "mobile")
    assert normalize_phone("050 123 4567", "UAE") == ("+971501234567", "mobile")
    assert normalize_phone("(212) 555-1234", "United States")[0] == "+12125551234"
    assert normalize_phone("+44 116 251 0000", "India")[0] == "+441162510000"
    assert [p for p, _ in extract_phones("Call +44 116 251 0000 or 0116 251 0001", "United Kingdom")] == ["+441162510000", "+441162510001"]
    assert wa_link("+447911123456") == "https://wa.me/447911123456"


def test_country():
    assert find_country("112 Belgrave Rd, Leicester LE4 5AT, United Kingdom") == "United Kingdom"
    assert find_country("Karama, Dubai, UAE") == "United Arab Emirates"
    assert find_country("Little India, Singapore") == "Singapore"
    assert find_country("MG Road, Pune") is None


def test_reputation_order():
    pts = lambda r, n: reputation(r, n, RC)[0]
    assert pts(4.5, 900) > pts(5.0, 3)          # many reviews beat a tiny perfect score
    assert pts(4.4, 1200) > pts(4.4, 100) > pts(4.4, 10)   # more reviews, more points
    assert pts(4.7, 500) > pts(4.0, 500)        # more stars, more points
    assert pts(2.6, 400) < pts(4.0, 400)        # poorly rated is penalised
    assert pts(0, 0) == 0
    assert pts(4.8, 100000) <= RC["volume_max"] + RC["stars_max"]


def test_classify():
    assert classify("Tiny Spice Shop", "Indian grocery store", country="UK") == "ethnic_grocery"
    assert classify("Sharma Kirana", "Indian grocery store", country="India") == "grocery_retail"
    assert classify("Al Adil Foodstuff Trading LLC", "Wholesaler") == "food_importer"
    assert classify("BAPS Shri Swaminarayan Mandir", "Hindu temple") == "temple_kitchen"
    assert classify("Kumar Hing Bhandar", "Spice store") == "hing_trade"
    assert classify("Desi Dhaba", "Indian restaurant") == "restaurant"


def test_crosscheck_match():
    assert similarity("Agarwal Masala Udyog", "Agarwal Masala Udyog Pvt. Ltd.") > 0.9
    assert similarity("Agarwal Masala Udyog", "Totally Different Traders") < 0.5
    lead = {"name": "Shree Bikaner Namkeen Bhandar", "city": "Bikaner"}
    recs = [{"name": "Bikaner Namkeen Bhandar", "city": "Bikaner"}, {"name": "Shree Bikaner Namkeen Bhandar", "city": "Jaipur"}]
    m, s = best_match(lead, recs)
    assert m and m["city"] == "Bikaner"


def test_maps_closed_and_country():
    html = '<h1>Old Sweets</h1><span>Permanently closed</span><button data-item-id="address" aria-label="Address: 1 High St, Leicester, United Kingdom">x</button>'
    r = GoogleMaps.parse_place(html, "https://www.google.com/maps/place/x")
    assert r["closed"] and r["country"] == "United Kingdom"


if __name__ == "__main__":
    for n, f in list(globals().items()):
        if n.startswith("test_"):
            f(); print("PASS", n)
