"""4.2.8: only hing buyers get good grades; search sessions; known Maps places are skipped."""
import os, sys, tempfile, json

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault("LEADDESK_DB", os.path.join(tempfile.mkdtemp(), "t.db"))
import app as A
from core import seed, db, leads, scoring, jobs
from core.relevance import judge, card_category

seed.seed()


def test_judge_examples():
    assert judge("JK Cement - Chawla Traders", "Cement Supplier", "", "spice wholesaler")[0] == "not"
    assert judge("GOPAL RMC", "Ready mix concrete supplier", "", "instant mix manufacturer")[0] == "not"
    assert judge("Kumar Medicos", "")[0] == "not"
    assert judge("Ram Kitchen Studio", "Kitchen furniture store")[0] == "not"
    assert judge("Sharma Masala Udyog", "Manufacturer")[0] == "buyer"
    assert judge("Agarwal Caterers", "Caterer")[0] == "buyer"
    assert judge("XYZ Herbals Pvt Ltd", "Pharmaceutical company")[0] == "buyer"
    assert judge("Cipla Ltd", "Pharmaceutical company")[0] == "check"
    assert judge("Gupta Enterprises", "Manufacturer", "", "namkeen manufacturer")[0] == "likely"
    assert judge("Gupta Enterprises", "")[0] == "check"
    assert judge("Anything", "Cement Supplier", override=1)[0] == "buyer"
    assert judge("Sharma Masala", "Spice store", override=0)[0] == "not"


def test_card_category():
    assert card_category("Gopal RMC | 4.6 | (210) | Ready mix concrete supplier | · | Rohtak", "Gopal RMC") == "Ready mix concrete supplier"
    assert card_category("Shree Spices | No reviews | Spices Wholesaler | · | Khari Baoli", "Shree Spices") == "Spices Wholesaler"


def _add(**kw):
    base = {"name": "Test", "phones": ["9876543210"], "city": "Delhi", "rating": 4.8, "reviews": 2000,
            "search_keyword": "spice wholesaler", "website": "https://x.example.com"}
    base.update(kw)
    lid, how = leads.upsert(base, "google_maps")
    scoring.rescore(lid)
    return db.q("SELECT * FROM leads WHERE id=?", (lid,), one=True)


def test_cement_supplier_is_grade_d_even_with_great_reviews():
    l = _add(name="JK Cement Chawla", category="Cement Supplier", phones=["9811111111"])
    assert l["grade"] == "D" and l["relevance"] == "not"
    assert l["segment"] == "other"
    assert "Not a hing buyer" in json.loads(l["score_breakdown"])[0][0]


def test_unclear_capped_at_c_and_override_lifts_it():
    l = _add(name="Bharat Pharma Ltd", category="Pharmaceutical company", phones=["9822222222"])
    assert l["grade"] in ("C", "D")
    A.app.test_client().patch(f"/api/leads/{l['id']}", json={"relevant": 1})
    l2 = db.q("SELECT * FROM leads WHERE id=?", (l["id"],), one=True)
    assert l2["relevance"] == "buyer" and l2["score"] >= l["score"]


def test_sessions_and_known_places():
    jid = jobs.create_job("scrape", {"keywords": ["spice wholesaler"], "places": ["Delhi"]})
    db.update("jobs", jid, {"started_at": db.now()})
    ctx = jobs.JobCtx(jid)
    url = "https://www.google.com/maps/place/Shree+Spices/data=!4m7!3m6!1s0x390cfd5b347eb62d:0x52c2b7494e204dce!8m2"
    ctx.emit({"name": "Shree Spices Khari Baoli", "phones": ["9833333333"], "category": "Spices Wholesaler",
              "city": "Delhi", "source_url": url, "search_keyword": "spice wholesaler", "_source": "google_maps"})
    lid = ctx.new_ids[0]
    assert db.q("SELECT first_job_id FROM leads WHERE id=?", (lid,), one=True)["first_job_id"] == jid
    # the next session finds the same place: skipped, but recorded as "found again"
    jid2 = jobs.create_job("scrape", {"keywords": ["masala"], "places": ["Delhi"]})
    ctx2 = jobs.JobCtx(jid2)
    assert ctx2.known_place(url + "?hl=en") == lid
    ctx2.found_again(lid)
    c = A.app.test_client()
    r = c.get(f"/api/leads?session={jid}").get_json()
    assert [x["id"] for x in r["rows"]] == [lid]
    r = c.get(f"/api/leads?again={jid2}").get_json()
    assert [x["id"] for x in r["rows"]] == [lid]
    s = c.get("/api/sessions").get_json()
    row = next(x for x in s["rows"] if x["id"] == jid)
    assert row["new"] == 1
    assert next(x for x in s["rows"] if x["id"] == jid2)["again"] == 1


def test_emptying_the_list_forgets_searches_done():
    db.x("INSERT OR REPLACE INTO searches_done(source, keyword, city, ran_at) VALUES('google_maps','x','Delhi',?)", (db.now(),))
    ids = [r["id"] for r in db.q("SELECT id FROM leads")]
    leads.delete_leads(ids)
    assert not db.q("SELECT 1 FROM searches_done LIMIT 1", one=True)


def test_only_leads_inside_the_chosen_states_are_kept():
    from core.utils import locate
    assert locate("B-12, Sector 63, Noida, Uttar Pradesh 201301")[0] == "Uttar Pradesh"
    assert locate("Shop 5, Old Delhi Road, Gurugram 122001")[0] == "Haryana"      # PIN code beats the road name
    assert locate("SCO 9, Zirakpur, Punjab 140603")[0] == "Punjab"
    jid = jobs.create_job("scrape", {"keywords": ["masala company"], "places": [{"label": "Gurugram", "region": "Haryana"}]})
    ctx = jobs.JobCtx(jid)
    ctx.area = {"states": {"Haryana"}, "countries": {"India"}}
    base = {"category": "Spices Wholesaler", "search_keyword": "masala company", "_source": "google_maps",
            "city": "Gurugram", "state": "Haryana"}             # the search's own city/state hint
    ctx.emit({**base, "name": "Noida Spice Co", "phones": ["9844444441"], "address": "Sector 63, Noida, Uttar Pradesh 201301"})
    ctx.emit({**base, "name": "Delhi Masala Mart", "phones": ["9844444442"], "address": "Khari Baoli, Delhi 110006"})
    ctx.emit({**base, "name": "Gurgaon Masale", "phones": ["9844444443"], "address": "Sector 14, Gurugram, Haryana 122001"})
    ctx.emit({**base, "name": "Panipat", "phones": [], "address": ""})                       # a town's own page
    names = [r["name"] for r in db.q("SELECT name FROM leads WHERE first_job_id=?", (jid,))]
    assert names == ["Gurgaon Masale"]
    assert len(ctx.outside) == 2


def test_a_lead_gets_its_real_city_not_the_searched_one():
    lid, _ = leads.upsert({"name": "Shree Ghaziabad Spices", "phones": ["9855555551"], "city": "Gurugram",
                           "state": "Haryana", "address": "Raj Nagar, Ghaziabad, Uttar Pradesh 201002"}, "google_maps")
    r = db.q("SELECT city, state FROM leads WHERE id=?", (lid,), one=True)
    assert (r["city"], r["state"]) == ("Ghaziabad", "Uttar Pradesh")


def test_pin_codes_of_border_areas():
    from core.utils import pin_state, locate
    assert pin_state("823001") == "Bihar" and pin_state("834001") == "Jharkhand" and pin_state("814112") == "Jharkhand"
    assert pin_state("160062") is None                      # Chandigarh and Mohali share 160
    assert locate("Phase 7, Sahibzada Ajit Singh Nagar, Punjab 160062")[0] == "Punjab"
    assert locate("Sector 17, Chandigarh 160017")[0] == "Chandigarh"
    assert pin_state("201301") == "Uttar Pradesh" and pin_state("122001") == "Haryana" and pin_state("110006") == "Delhi"
