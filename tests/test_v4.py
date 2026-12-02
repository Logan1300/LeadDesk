"""Tests for v3.1: Google-Maps-only scoring and state-wise cities."""
import json, os, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["LEADDESK_DB"] = os.path.join(tempfile.mkdtemp(), "t.db")
from core import seed, db
seed.seed()
from core.scoring import compute, maps_only
from core.india import STATES_CITIES
from core.utils import find_city, find_state
from core import jobs


def lead(**kw):
    d = dict(name="Agarwal Masala Udyog", segment="spice_manufacturer", category="Spice manufacturer", city="Delhi",
             country="India", phone="+919810000000", phone_type="mobile", stage="New", sources='["google_maps"]',
             ratings=json.dumps({"google_maps": {"rating": 4.4, "reviews": 40}}))
    d.update(kw)
    return d


def test_maps_only_not_penalised():
    maps = compute(lead())[0]
    checked_no_extra = compute(lead(crosschecked_at="2026-12-01 10:00:00"))[0]
    assert maps > checked_no_extra          # checked and nothing found = real information; unchecked = unknown
    full = compute(lead(sources='["google_maps","indiamart"]', gstin="07AAAAA1111A1Z1", crosschecked_at="x"))[0]
    assert abs(maps - full) <= 3            # Maps-only lead scores about the same as a fully verified one


def test_b2b_reviews_benchmark():
    factory = compute(lead(ratings=json.dumps({"google_maps": {"rating": 4.4, "reviews": 40}})))[3]
    sweets = compute(lead(segment="sweets", category="Sweet shop", ratings=json.dumps({"google_maps": {"rating": 4.4, "reviews": 40}})))[3]
    assert factory > sweets                 # 40 reviews is a lot for a factory, little for a sweet shop


def test_maps_only_detection():
    assert maps_only(lead())
    assert not maps_only(lead(sources='["google_maps","justdial"]'))
    assert maps_only(lead(country="United Kingdom", crosschecked_at="x"))


def test_every_state_present():
    for st in ("Uttar Pradesh", "Rajasthan", "Bihar", "Sikkim", "Ladakh", "Delhi", "Telangana", "Kerala",
               "Andaman and Nicobar Islands", "Lakshadweep", "Puducherry", "Chandigarh", "Jammu and Kashmir"):
        assert STATES_CITIES.get(st), st
    assert len(STATES_CITIES) == 36
    n = db.q("SELECT count(*) n FROM cities WHERE country='India'", one=True)["n"]
    assert n >= 1600
    top = db.q("SELECT name FROM cities WHERE country='India' AND tier=1", one=True)
    assert top                                # top cities are still there
    labels = [r["name"] for r in db.q("SELECT name FROM cities WHERE country='India'")]
    assert len(labels) == len(set(labels))    # no two states share a label


def test_city_detection_state_aware():
    assert find_city("Station Road, Udaipur, Tripura 799120") == "Udaipur"
    assert find_state("Station Road, Udaipur, Tripura 799120") == "Tripura"
    assert find_city("Shop 4, Sabzi Mandi, Azadpur, Delhi 110033") == "Delhi"
    assert find_city("NH 58, Muzaffarnagar, Uttar Pradesh 251001") == "Muzaffarnagar"


def test_place_text_and_order():
    pls = jobs._places({"places": [{"label": "Lalganj, Uttar Pradesh", "country": "India"}, {"label": "Agra", "country": "India"},
                                   {"label": "Achhnera", "country": "India"}]})
    texts = [jobs._place_text(p) for p in pls]
    assert texts[0] == "Lalganj, Uttar Pradesh" and texts[1] == "Agra" and texts[2] == "Achhnera, Uttar Pradesh"
    combos = jobs._ordered(["google_maps"], ["namkeen manufacturer", "caterers"], pls)
    assert [c[2]["label"] for c in combos][:2] == ["Agra", "Agra"]   # big city with every keyword first


if __name__ == "__main__":
    for n, f in list(globals().items()):
        if n.startswith("test_"):
            f(); print("PASS", n)
