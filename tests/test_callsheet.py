"""Printable call sheets: who is left out, fair split between callers, three layouts in three languages."""
import os, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["LEADDESK_DB"] = os.path.join(tempfile.mkdtemp(), "t.db")
from core import seed, db, callsheet as cs
seed.seed()


def add(name, **kw):
    d = dict(name=name, phone="+919810000%03d" % (len(name) * 7 % 1000), phone_type="mobile", segment="spice_manufacturer",
             stage="New", score=50, grade="B", city="Patna", state="Bihar", country="India", do_not_contact=0)
    d.update(kw)
    return db.insert("leads", d)


for i in range(9):
    add(f"Masala Co {i}", score=90 - i)
for i in range(4):
    add(f"Hotel {i}", segment="hotel_chain", score=70 - i)
add("Already Won", stage="Won")
add("Said No", stage="Lost")
add("Do Not Call", do_not_contact=1)
add("No Phone", phone=None)


def test_left_out():
    rows, left = cs.select_leads("1=1", [], "ORDER BY score DESC")
    names = {r["name"] for r in rows}
    assert len(rows) == 13 and left == 1
    assert not names & {"Already Won", "Said No", "Do Not Call", "No Phone"}


def test_fair_split():
    rows, _ = cs.select_leads("1=1", [], "ORDER BY score DESC")
    parts = cs.split_between(rows, ["Amit", "Rahul", "Pooja"])
    sizes = sorted(len(v) for v in parts.values())
    assert sum(sizes) == 13 and sizes[-1] - sizes[0] <= 2
    assert parts["Amit"][0]["name"] == "Masala Co 0" and parts["Rahul"][0]["name"] == "Masala Co 1"   # best leads spread out


def test_layouts_and_languages():
    rows, _ = cs.select_leads("1=1", [], "ORDER BY score DESC")
    for fmt in cs.FORMATS:
        for lang in cs.LANGS:
            h = cs.build_html(rows, fmt, lang, ["Amit", "Rahul"], "Shri Ishan Industries")
            assert "Masala Co 0" in h and "Hotel 0" in h
            assert ("मसाला निर्माता" in h) == (lang != "en")            # Hindi category names
            assert ("Spice &amp; masala manufacturers" in h) == (lang != "hi")
            assert h.count('class="caller-block"') == 2               # one section per caller
            assert ("landscape" in h) == (fmt == "standard")
    # categories in the library order, best first inside each
    h = cs.build_html(rows, "minimal", "en")
    assert h.index("Masala Co 0") < h.index("Masala Co 8") < h.index("Hotel 0")


def test_phone_formats():
    assert cs._phone("+919810012345") == "98100 12345"
    assert cs._phone("+916122345678", "landline").startswith("0612")
    assert cs._phone("+447911123456").startswith("+44")


if __name__ == "__main__":
    for n, f in list(globals().items()):
        if n.startswith("test_"):
            f(); print("ok", n)
