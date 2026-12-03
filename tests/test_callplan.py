"""The call plan: 6 tries spaced out, rest, one more try, then stop; answering starts again."""
import os, sys, tempfile
from datetime import datetime
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["LEADDESK_DB"] = os.path.join(tempfile.mkdtemp(), "t.db")
from core import seed, db, callplan
seed.seed()


def walk(start, n):
    """Make n unanswered calls, each at the time the plan asked for. Returns the call times and the final lead."""
    lead, now, times = {"call_attempts": 0, "plan_status": "", "stage": "New", "last_contacted_at": None}, start, [start]
    for _ in range(n):
        upd, nxt, _title = callplan.on_unanswered(lead, "no_answer", now)
        lead.update(upd)
        lead["last_contacted_at"] = now.strftime("%Y-%m-%d %H:%M:%S")
        if not nxt:
            break
        now = nxt
        times.append(now)
    return times, lead


def test_six_tries_then_rest_then_stop():
    start = datetime(2026, 12, 1, 11, 0)             # Tuesday 11 am
    times, lead = walk(start, 10)
    days = [(t.date() - start.date()).days + 1 for t in times]
    assert days[:6] == [1, 1, 2, 4, 7, 14], days      # Day 1 am, Day 1 pm, Day 2, Day 4, Day 7, Day 14
    assert times[1].hour == 16                         # same-day retry in the afternoon
    assert len({t.hour for t in times[:6]}) == 2       # tries move between morning and afternoon
    assert all(t.weekday() != 6 for t in times)        # never on a Sunday
    assert 58 <= (times[6] - times[5]).days <= 62      # rest about 2 months
    assert lead["plan_status"] == "stopped" and len(times) == 7


def test_answer_resets():
    lead = {"call_attempts": 4, "plan_status": "resting"}
    lead.update(callplan.on_answered())
    assert lead == {"call_attempts": 0, "plan_status": ""}


def test_status_words():
    s = callplan.status({"call_attempts": 2, "plan_status": "", "stage": "Contacted", "last_contacted_at": "2026-12-01 11:00:00",
                         "next_followup_at": "2026-12-03 16:00:00"}, now=datetime(2026, 12, 2, 9, 0))
    assert s["code"] == "trying" and s["label"].startswith("Try 3 of 6")
    assert callplan.status({"stage": "New"})["code"] == "new"
    assert "Stopped" in callplan.status({"plan_status": "stopped", "stage": "Contacted", "last_contacted_at": "x"})["label"]


def test_custom_plan():
    callplan.save(gaps=[1, 2], rest_days=0, after_rest=0)
    times, lead = walk(datetime(2026, 12, 1, 11, 0), 5)
    assert len(times) == 3 and lead["plan_status"] == "stopped"   # 3 tries, no rest → stop
    callplan.save(gaps=callplan.DEFAULT["gaps"], rest_days=60, after_rest=1)


if __name__ == "__main__":
    for n, f in list(globals().items()):
        if n.startswith("test_"):
            f(); print("ok", n)
