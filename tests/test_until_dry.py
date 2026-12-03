"""'Keep going until good leads run out': stops by itself, drops keywords that find nothing good."""
import os, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["LEADDESK_DB"] = os.path.join(tempfile.mkdtemp(), "t.db")
from core import seed, db, jobs
seed.seed()
import scrapers.browser as browser_mod
import scrapers.sources as sources_mod


class FakeBrowser:
    def __init__(self, ctx): self.place = {}
    def __enter__(self): return self
    def __exit__(self, *a): return False
    def hint(self, c): return (c, "India", "Bihar")
    def pause(self): pass


class FakeMaps:
    label = "Google Maps"
    def __init__(self, good_places): self.good_places, self.calls = good_places, []
    def search(self, b, keyword, city, limit):
        self.calls.append((keyword, city))
        n = len(self.calls)
        return [{"name": f"Biz {n}-{i}", "phone": f"+9198{n:04d}{i:04d}", "city": city, "_good": city.split(",")[0] in self.good_places}
                for i in range(2)]


def run(params, good_places):
    fake = FakeMaps(good_places)
    old_b, old_src, old_up = browser_mod.Browser, dict(sources_mod.SOURCES), jobs.leads.upsert
    browser_mod.Browser = FakeBrowser
    sources_mod.SOURCES["google_maps"] = fake
    sources_mod._to_lead = lambda r, s, k, *a: dict(r)

    def upsert(raw, src="manual", rescore=True):
        lid = db.insert("leads", {"name": raw["name"], "phone": raw["phone"], "city": raw["city"], "stage": "New",
                                  "grade": "A" if raw.get("_good") else "D", "score": 80 if raw.get("_good") else 5})
        return lid, "added"
    jobs.leads.upsert = upsert
    try:
        jid = jobs.create_job("scrape", params)
        ctx = jobs.JobCtx(jid)
        jobs.run_scrape(ctx, params)
        return fake.calls, ctx
    finally:
        browser_mod.Browser, jobs.leads.upsert = old_b, old_up
        sources_mod.SOURCES.clear(); sources_mod.SOURCES.update(old_src)


def places(n):
    return [{"label": f"Town{i}", "city": f"Town{i}", "country": "India", "region": "Bihar", "tier": 3} for i in range(n)]


def test_stops_when_good_leads_run_out():
    p = {"sources": ["google_maps"], "keywords": ["masala manufacturer"], "places": places(100), "limit": 20,
         "skip_recent_days": 0, "enrich": False, "until_dry": {"grades": ["A", "B", "C"], "streak": 25, "kw_towns": 8}}
    calls, ctx = run(p, good_places={f"Town{i}" for i in range(10)})
    assert len(calls) == 10 + 25            # 10 good towns, then 25 in a row with nothing good → stop
    assert "good leads ran out" in ctx.note


def test_drops_keyword_with_nothing_good():
    p = {"sources": ["google_maps"], "keywords": ["masala manufacturer", "hing trader"], "places": places(40), "limit": 20,
         "skip_recent_days": 0, "enrich": False, "until_dry": {"streak": 25, "kw_towns": 8}}
    calls, ctx = run(p, good_places={f"Town{i}" for i in range(40)} - set())
    # every town is good for both keywords here → nothing dropped, all 80 searches run
    assert len(calls) == 80 and not ctx.note
    calls, ctx = run(p, good_places=set())
    assert len(calls) <= 2 * 8 + 1 and ctx.note   # both keywords dropped after 8 places each (or streak) → stops early


def test_normal_mode_unchanged():
    p = {"sources": ["google_maps"], "keywords": ["masala manufacturer"], "places": places(30), "limit": 20,
         "skip_recent_days": 0, "enrich": False}
    calls, ctx = run(p, good_places=set())
    assert len(calls) == 30 and not ctx.note


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn(); print("ok", name)
