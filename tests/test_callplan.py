"""The call plan by grade (research playbook): A 6 tries + rest round, B 4, C 2, D never; afternoons first in India."""
import os, sys, tempfile
from datetime import datetime
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["LEADDESK_DB"] = os.path.join(tempfile.mkdtemp(), "t.db")
from core import seed, db, callplan
seed.seed()


def walk(grade, start, n, **extra):
    """n unanswered calls, each made exactly when the plan asked. Returns call times, the final lead, WhatsApp steps."""
    lead = {"grade": grade, "call_attempts": 0, "plan_status": "", "stage": "New", "last_contacted_at": None, **extra}
    now, times, wa = start, [start], []
    for k in range(n):
        upd, nxt, _t, send_wa = callplan.on_unanswered(lead, "no_answer", now)
        lead.update(upd)
        lead["last_contacted_at"] = now.strftime("%Y-%m-%d %H:%M:%S")
        if send_wa:
            wa.append(k + 1)
        if not nxt:
            break
        now = nxt
        times.append(now)
    return times, lead, wa


def days(times):
    return [((t.date() - times[0].date()).days + 1, "M" if t.hour < 13 else "A") for t in times]


MON = datetime(2026, 12, 7, 10, 0)   # a Monday morning


def test_A_plan():
    times, lead, wa = walk("A", MON, 20)
    # day 7 falls on a Sunday when starting on a Monday, so it moves to Monday (day 8)
    assert days(times)[:6] == [(1, "M"), (1, "A"), (3, "A"), (5, "M"), (8, "A"), (9, "A")]
    assert (times[7].date() - times[6].date()).days >= 2     # 2nd retry 2 days after the 1st (rest round)
    assert wa == [2]                                        # one WhatsApp intro after the 2nd missed call
    assert 55 <= (times[6] - times[5]).days <= 62           # rest ~60 days
    assert len(times) == 8 and lead["plan_status"] == "stopped"   # 6 tries + 2 after the rest, then stop
    assert all(t.weekday() != 6 for t in times)


def test_B_and_C_plans():
    times, lead, wa = walk("B", datetime(2026, 12, 7, 16, 0), 20)
    # day 6 is a Saturday afternoon → moves to Monday afternoon (day 8)
    assert days(times) == [(1, "A"), (2, "M"), (4, "A"), (8, "A")] and lead["plan_status"] == "stopped" and wa == [2]
    times, lead, wa = walk("C", datetime(2026, 12, 7, 16, 0), 20)
    assert days(times) == [(1, "A"), (3, "M")] and lead["plan_status"] == "stopped" and wa == [2]


def test_times_and_closed_days():
    # B try 2 is a morning; started on Friday afternoon it lands on Saturday morning (allowed)
    times, _, _ = walk("B", datetime(2026, 12, 11, 16, 0), 2)
    assert times[1].weekday() == 5 and times[1].hour == 10
    # an afternoon try never lands on a Saturday: C try 1 Thursday pm → try 2 day 3 = Saturday morning is fine;
    # B try 3 (day 4, afternoon) from a Thursday start → Sunday → Monday afternoon
    times, _, _ = walk("B", datetime(2026, 12, 10, 16, 0), 3)
    assert times[2].weekday() == 0 and times[2].hour == 16
    # weekly closing day (Tuesday = 1) is skipped
    times, _, _ = walk("B", datetime(2026, 12, 7, 16, 0), 2, weekly_off=1)
    assert times[1].weekday() != 1
    assert all(t.hour in (10, 16) for t in times)


def test_busy_does_not_use_a_try():
    lead = {"grade": "A", "call_attempts": 1, "plan_status": "", "plan_started_at": "2026-12-07", "stage": "Contacted"}
    upd, nxt, title, _ = callplan.on_unanswered(lead, "busy", datetime(2026, 12, 7, 11, 0))
    assert "call_attempts" not in upd and nxt.hour == 13 and "busy" in title.lower()


def test_grade_fixed_at_try_1_and_D_never():
    lead = {"grade": "A", "call_attempts": 0, "plan_status": "", "stage": "New", "last_contacted_at": None}
    upd, *_ = callplan.on_unanswered(lead, "no_answer", MON)
    assert upd["plan_grade"] == "A"
    lead.update(upd, grade="B")                       # missed calls lowered the score — the A plan continues
    assert callplan.plan_grade(lead) == "A"
    assert callplan.status({"grade": "D", "stage": "New"})["code"] == "skip"
    assert callplan.plan_grade({"grade": "D", "tags": "enquiry"}) == "A"   # an enquiry always gets the A plan


def test_answer_resets_and_custom_plan():
    lead = {"call_attempts": 4, "plan_status": "resting", "plan_started_at": "2026-12-01"}
    lead.update(callplan.on_answered())
    assert lead["call_attempts"] == 0 and lead["plan_status"] == "" and lead["plan_started_at"] is None
    callplan.save("C", steps="1A 2A 4M")
    times, lead, _ = walk("C", datetime(2026, 12, 7, 16, 0), 10)
    assert len(times) == 3 and lead["plan_status"] == "stopped"
    callplan.reset()
    assert callplan.plans()["C"]["steps"] == ["1A", "3M"]


if __name__ == "__main__":
    for n, f in list(globals().items()):
        if n.startswith("test_"):
            f(); print("ok", n)
