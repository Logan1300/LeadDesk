"""The call plan: how many times to try a lead that does not pick up, how far apart, and when to stop.

Research (Velocify / Leads360, ~3.5 million leads): 93% of leads that became customers were first reached by the
6th call attempt, and only 7% after that. Attempts spaced 1–2 days apart get the most answers; answers fall off
sharply after about 7 attempts. So by default:

    try 1  day 1 morning      try 4  day 4
    try 2  day 1 afternoon    try 5  day 7
    try 3  day 2              try 6  day 14
    → no answer after 6 tries: rest 60 days, then one more try → still nothing: stop (leave this contact).

Talking to someone (any answered outcome) resets the count. Tries alternate between the late-morning and
late-afternoon slot, the times business owners pick up most (lunch hours avoided, no Sundays).
"""
from datetime import datetime, timedelta

from core import db

DEFAULT = {"gaps": [0.5, 1, 2, 3, 7], "rest_days": 60, "after_rest": 1}
SLOTS = (11, 16)
UNANSWERED = ("no_answer", "switched_off", "busy")


_cache = {"at": 0, "p": None}


def plan():
    import time
    if _cache["p"] and time.time() - _cache["at"] < 5:
        return _cache["p"]
    p = dict(DEFAULT)
    p.update(db.get_setting("call_plan", {}) or {})
    gaps = [float(g) for g in (p.get("gaps") or DEFAULT["gaps"]) if float(g) > 0][:11]
    p["gaps"] = gaps or DEFAULT["gaps"]
    p["tries"] = len(p["gaps"]) + 1
    p["rest_days"] = max(0, int(p.get("rest_days") or 0))
    p["after_rest"] = max(0, int(p.get("after_rest") or 0))
    _cache.update(at=time.time(), p=p)
    return p


def save(gaps=None, rest_days=None, after_rest=None):
    cur = db.get_setting("call_plan", {}) or {}
    if gaps is not None:
        cur["gaps"] = [g for g in (float(x) for x in gaps) if 0 < g <= 90][:11] or DEFAULT["gaps"]
    if rest_days is not None:
        cur["rest_days"] = max(0, min(365, int(rest_days)))
    if after_rest is not None:
        cur["after_rest"] = max(0, min(5, int(after_rest)))
    db.set_setting("call_plan", cur)
    _cache["p"] = None
    return plan()


def next_working_day(d, days=1):
    d = d + timedelta(days=days)
    while d.weekday() == 6:
        d += timedelta(days=1)
    return d


def _other_slot(now):
    return SLOTS[1] if now.hour < 13 else SLOTS[0]


def _after(now, gap):
    """When the next try is due, `gap` days after a try made at `now` (0.5 = later the same day)."""
    if gap < 1:
        if now.hour < 13 and now.weekday() != 6:
            return now.replace(hour=SLOTS[1], minute=0, second=0, microsecond=0)
        return next_working_day(now).replace(hour=SLOTS[0], minute=0, second=0, microsecond=0)
    # switch between morning and afternoon so the lead is tried at different times of day
    return next_working_day(now, int(round(gap))).replace(hour=_other_slot(now), minute=0, second=0, microsecond=0)


def on_unanswered(lead, outcome, now=None):
    """A call that nobody answered. Returns (fields to update, next try time or None, task title)."""
    now = now or datetime.now()
    p = plan()
    status = lead.get("plan_status") or ""
    streak = (lead.get("call_attempts") or 0) + 1           # unanswered tries in a row (this round)
    if status == "stopped":
        return {"call_attempts": streak}, None, None
    if status == "resting":
        if streak >= max(1, p["after_rest"]):
            return {"call_attempts": streak, "plan_status": "stopped"}, None, None
        return {"call_attempts": streak}, _after(now, 1), f"Try again after the rest ({streak + 1} of {p['after_rest']})"
    if outcome == "busy" and streak < p["tries"]:
        t = now + timedelta(hours=2)
        t = t if t.hour < 18 else next_working_day(now).replace(hour=SLOTS[0], minute=0, second=0, microsecond=0)
        return {"call_attempts": streak}, t, f"Try {streak + 1} of {p['tries']} (was busy)"
    if streak < p["tries"]:
        return {"call_attempts": streak}, _after(now, p["gaps"][streak - 1]), f"Try {streak + 1} of {p['tries']}"
    # all tries used without an answer
    if p["rest_days"] and p["after_rest"]:
        t = next_working_day(now, p["rest_days"]).replace(hour=SLOTS[0], minute=0, second=0, microsecond=0)
        return {"call_attempts": 0, "plan_status": "resting"}, t, f"Rest over — try again ({p['tries']} tries, no answer)"
    return {"call_attempts": streak, "plan_status": "stopped"}, None, None


def on_answered():
    """Someone picked up: start the count again."""
    return {"call_attempts": 0, "plan_status": ""}


def status(lead, now=None):
    """Plain words for where a lead is in the plan, e.g. 'Try 3 of 6 · due Thu 4 Dec'."""
    now = now or datetime.now()
    p = plan()
    st = lead.get("plan_status") or ""
    n = lead.get("call_attempts") or 0
    due = lead.get("next_followup_at")
    when = ""
    if due:
        try:
            d = datetime.strptime(due[:16], "%Y-%m-%d %H:%M")
            when = ("today" if d.date() == now.date() else "late" if d < now else d.strftime("%a %d %b"))
        except Exception:
            when = due[:10]
    if lead.get("stage") in ("Won", "Lost"):
        return {"code": "closed", "try": n, "of": p["tries"], "label": ""}
    if not (lead.get("phone") or lead.get("phone2") or lead.get("whatsapp")) and "phone" in lead:
        return {"code": "nophone", "try": n, "of": p["tries"], "label": "No working number — find a new one"}
    if st == "stopped":
        total = p["tries"] + p["after_rest"]
        return {"code": "stopped", "try": n, "of": p["tries"], "label": f"Stopped — no answer after {total} tries"}
    if st == "resting":
        return {"code": "resting", "try": n, "of": p["tries"],
                "label": f"Resting till {when} ({p['tries']} tries, no answer)" if when else "Resting"}
    if not lead.get("last_contacted_at"):
        return {"code": "new", "try": 0, "of": p["tries"], "label": "Not called yet · try 1 of %d" % p["tries"]}
    if n:
        return {"code": "trying", "try": n, "of": p["tries"],
                "label": f"Try {n + 1} of {p['tries']}" + (f" · due {when}" if when else "")}
    return {"code": "talking", "try": 0, "of": p["tries"], "label": ("Next call " + when) if when else "In touch"}


def schedule_text(p=None):
    """The plan as short text for the sheet and Settings: Day 1 morning · Day 1 afternoon · Day 2 · …"""
    p = p or plan()
    out, d = ["Day 1"], 1.0
    for g in p["gaps"]:
        if g < 1:
            out.append(f"Day {int(d)} later")
        else:
            d += round(g)
            out.append(f"Day {int(d)}")
    return out
