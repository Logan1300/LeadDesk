"""The call plan: how many times to try a lead that does not pick up, when, and when to stop — by grade.

From the research report "B2B phone lead contact playbook" (Dec 2026):
- About 6 attempts is the ceiling (Velocify, ~3.5M leads: 93% of converted leads reached by the 6th call; 7+ calls
  convert 45% worse). For cold outbound lists the sweet spot is 3, max ~6, gaps of 2 days or less (XANT 2020,
  479,140 cadences). So effort falls with the grade: A 6 tries, B 4, C 2. D is never called.
- Indian pickup is best 15:00–17:30 and worst 11:00–15:00 (Callyzer), so the main slot is the afternoon (AFT, 16:00)
  with 10:00 as the morning backup (MOR). Saturdays: morning only. No Sundays, and no calls on a lead's weekly-off day.
- One plain WhatsApp introduction after the 2nd missed call (two channels beat one; Meta allows only a first message
  without an opt-in). A leads rest 60 days after 6 tries (or until 1 September if sooner — festive buying), then get a
  WhatsApp and 2 more calls. B and C stop after their tries — no rest round (no evidence it pays).
- "Busy" (engaged tone) is redialled about 2 hours later and does not use up a try.
- The plan is fixed by the grade at try 1, even if missed calls lower the score during the round.
- Inbound enquiries (tag "enquiry") always get the A plan.

A step is written as day + window: "3A" = day 3, afternoon; "5M" = day 5, morning. Day 1 = the day of try 1.
"""
import re
import time
from datetime import date, datetime, timedelta

from core import db

MOR, AFT = 10, 16
PLANS_DEFAULT = {
    "A": {"steps": ["1M", "1A", "3A", "5M", "7A", "9A"], "wa_after": 2, "rest_days": 60, "retry": ["1A", "3M"]},
    "B": {"steps": ["1A", "2M", "4A", "6A"], "wa_after": 2, "rest_days": 0, "retry": []},
    "C": {"steps": ["1A", "3M"], "wa_after": 2, "rest_days": 0, "retry": []},
}
UNANSWERED = ("no_answer", "switched_off", "busy")
DAYS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
_cache = {"at": 0, "p": None}
_STEP = re.compile(r"^(\d{1,2})([MA])$")


def _clean_steps(steps):
    if isinstance(steps, str):
        steps = re.split(r"[\s,;]+", steps)
    out = []
    for s in steps or []:
        s = str(s).strip().upper()
        if _STEP.match(s) and int(s[:-1]) >= 1:
            out.append(s)
    return sorted(out, key=lambda s: (int(s[:-1]), 0 if s[-1] == "M" else 1))[:12]


def plans():
    """The plan for each grade (A, B, C) — defaults from the research, changeable on the Call sheets page."""
    if _cache["p"] and time.time() - _cache["at"] < 5:
        return _cache["p"]
    saved = db.get_setting("call_plans", {}) or {}
    out = {}
    for g, d in PLANS_DEFAULT.items():
        p = dict(d)
        p.update({k: v for k, v in (saved.get(g) or {}).items() if k in d})
        p["steps"] = _clean_steps(p["steps"]) or d["steps"]
        p["rest_days"] = max(0, min(365, int(p.get("rest_days") or 0)))
        p["retry"] = _clean_steps(p["retry"]) if p["rest_days"] else []
        p["wa_after"] = max(0, min(len(p["steps"]), int(p.get("wa_after") or 0)))
        p["tries"] = len(p["steps"])
        out[g] = p
    _cache.update(at=time.time(), p=out)
    return out


def save(grade, steps=None, rest_days=None, retry=None, wa_after=None):
    if grade not in PLANS_DEFAULT:
        raise ValueError("Grade must be A, B or C")
    cur = db.get_setting("call_plans", {}) or {}
    g = dict(cur.get(grade) or {})
    if steps is not None:
        st = _clean_steps(steps)
        if not st:
            raise ValueError("Write the tries like 1M 1A 3A (day number + M for morning or A for afternoon)")
        g["steps"] = st
    if rest_days is not None:
        g["rest_days"] = int(rest_days)
    if retry is not None:
        g["retry"] = _clean_steps(retry)
    if wa_after is not None:
        g["wa_after"] = int(wa_after)
    cur[grade] = g
    db.set_setting("call_plans", cur)
    _cache["p"] = None
    return plans()


def reset(grade=None):
    cur = db.get_setting("call_plans", {}) or {}
    if grade:
        cur.pop(grade, None)
    else:
        cur = {}
    db.set_setting("call_plans", cur)
    _cache["p"] = None
    return plans()


def plan_grade(lead):
    """Which plan a lead follows: fixed at try 1; enquiries always A; D (or no grade) gets no plan."""
    if lead.get("plan_grade") in PLANS_DEFAULT:
        return lead["plan_grade"]
    if "enquiry" in (lead.get("tags") or "").lower():
        return "A"
    g = lead.get("grade")
    return g if g in PLANS_DEFAULT else None


def first_window(lead):
    return plans()[plan_grade(lead) or "C"]["steps"][0][-1]


# ------------------------------------------------------------------ when is the next try
def _ok_day(d, window, off):
    if d.weekday() == 6:                         # Sunday
        return False
    if off is not None and d.weekday() == off:   # the lead's weekly closing day
        return False
    if window == "A" and d.weekday() == 5:       # Saturday afternoons are wasted on B2B
        return False
    return True


def _slot(d, window):
    return datetime(d.year, d.month, d.day, MOR if window == "M" else AFT)


def weekly_off(lead):
    try:
        v = int(lead.get("weekly_off"))
        return v if 0 <= v <= 6 else None
    except (TypeError, ValueError):
        return None


def when(start, step, now, off=None):
    """The time of a step (e.g. '3A') of a round that started on `start` — never in the past, never on a closed day."""
    day, window = int(step[:-1]), step[-1]
    d = start + timedelta(days=day - 1)
    for _ in range(40):
        if _ok_day(d, window, off) and _slot(d, window) > now:
            return _slot(d, window)
        d += timedelta(days=1)
    return _slot(d, window)


def on_unanswered(lead, outcome, now=None):
    """A call nobody answered. Returns (fields to update, next try time or None, task title, send WhatsApp intro now?)."""
    now = now or datetime.now()
    g = plan_grade(lead) or "C"          # a D lead called by hand gets the lightest plan
    p = plans()[g]
    off = weekly_off(lead)
    status = lead.get("plan_status") or ""
    n = lead.get("call_attempts") or 0
    upd = {}
    if not lead.get("plan_grade"):
        upd["plan_grade"] = g
    if status == "" and (n == 0 or not lead.get("plan_started_at")):
        upd["plan_started_at"] = now.strftime("%Y-%m-%d")      # try 1 of a new round
    start = datetime.strptime(str(upd.get("plan_started_at") or lead.get("plan_started_at"))[:10], "%Y-%m-%d").date()
    if status == "stopped":
        return upd, None, None, False
    if outcome == "busy":   # engaged tone: they are there — redial in ~2 hours, not counted as a try
        t = now + timedelta(hours=2)
        if t.hour >= 18 or t.date() != now.date():
            t = when(now.date() + timedelta(days=1), "1M", now, off)
        return upd, t, "Redial (was busy)", False
    streak = n + 1
    upd["call_attempts"] = streak
    if status == "resting":                 # the short round after the rest
        retry = p["retry"]
        if n == 0:                          # the first call after the rest starts the short round
            upd["plan_started_at"] = now.strftime("%Y-%m-%d")
            start = now.date()
        if streak < len(retry):
            return upd, when(start, retry[streak], now, off), f"{g} plan: try {streak + 1} of {len(retry)} after the rest", False
        upd["plan_status"] = "stopped"
        return upd, None, None, False
    wa = bool(p["wa_after"]) and streak == p["wa_after"]
    if streak < p["tries"]:
        return upd, when(start, p["steps"][streak], now, off), f"{g} plan: try {streak + 1} of {p['tries']}", wa
    # every try used without an answer
    if p["rest_days"] and p["retry"]:
        back = now.date() + timedelta(days=p["rest_days"])
        sept = date(now.year, 9, 1)
        if now.date() < sept < back:        # festive buying season: come back before the Diwali stock-up
            back = sept
        upd.update(call_attempts=0, plan_status="resting", plan_started_at=back.strftime("%Y-%m-%d"))
        return upd, when(back, p["retry"][0], now, off), f"{g} plan: rest over — WhatsApp new rates, then call", wa
    upd["plan_status"] = "stopped"
    return upd, None, None, wa


def on_answered():
    """Someone picked up: the no-answer plan ends (follow-ups take over); a later no-answer round starts fresh."""
    return {"call_attempts": 0, "plan_status": "", "plan_started_at": None}


# ------------------------------------------------------------------ plain words for the screen and the sheet
def _when_word(due, now):
    try:
        d = datetime.strptime(due[:16], "%Y-%m-%d %H:%M")
    except Exception:
        return (due or "")[:10]
    part = "morning" if d.hour < 13 else "afternoon"
    if d.date() == now.date():
        return f"today {part}"
    if d < now:
        return "late"
    return d.strftime("%a %d %b ") + part


def status(lead, now=None):
    """Where a lead is: 'A plan · try 3 of 6 · due Thu 04 Dec afternoon', 'Grade D — not called', …"""
    now = now or datetime.now()
    ps = plans()
    st = lead.get("plan_status") or ""
    g = plan_grade(lead)
    n = lead.get("call_attempts") or 0
    due = lead.get("next_followup_at")
    w = _when_word(due, now) if due else ""
    if lead.get("stage") in ("Won", "Lost"):
        return {"code": "closed", "grade": g, "try": n, "of": 0, "label": ""}
    if "phone" in lead and not (lead.get("phone") or lead.get("phone2") or lead.get("whatsapp")):
        return {"code": "nophone", "grade": g, "try": n, "of": 0, "label": "No working number — find a new one"}
    if not g and st == "" and not lead.get("last_contacted_at"):
        return {"code": "skip", "grade": lead.get("grade"), "try": 0, "of": 0, "label": "Grade D — not called"}
    p = ps[g or "C"]
    if st == "stopped":
        return {"code": "stopped", "grade": g, "try": n, "of": p["tries"], "label": f"Stopped — no answer ({g or 'C'} plan done)"}
    if st == "resting":
        tot = len(p["retry"])
        return {"code": "resting", "grade": g, "try": n, "of": tot,
                "label": f"Resting — back {w}" if n == 0 else f"After rest: try {n + 1} of {tot}" + (f" · due {w}" if w else "")}
    if not lead.get("last_contacted_at"):
        win = "morning" if p["steps"][0][-1] == "M" else "afternoon"
        return {"code": "new", "grade": g, "try": 0, "of": p["tries"], "label": f"{g} plan · not called yet · try 1 of {p['tries']} ({win})"}
    if n:
        return {"code": "trying", "grade": g, "try": n, "of": p["tries"],
                "label": f"{g or 'C'} plan · try {min(n + 1, p['tries'])} of {p['tries']}" + (f" · due {w}" if w else "")}
    return {"code": "talking", "grade": g, "try": 0, "of": p["tries"], "label": ("Next call " + w) if w else "In touch"}


def describe(g, p=None):
    """The plan as short words: ['Day 1 morning', 'Day 1 afternoon', …]."""
    p = p or plans()[g]
    return [f"Day {s[:-1]} {'morning' if s[-1] == 'M' else 'afternoon'}" for s in p["steps"]]
