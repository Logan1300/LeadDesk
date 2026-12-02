"""Background helper for the phone app. Every ~20 seconds it:
  • sends push alerts: search finished / stopped / needs you, email replies, follow-ups due now, a morning summary,
    email-sending problems, low laptop battery, and security events (new phone, blocked attempts);
  • starts "auto-pilot" searches you scheduled from the phone (e.g. every Monday 9:00);
  • keeps the laptop awake while a search runs (or always, if you chose that)."""
import json
import threading
import time
import traceback
from datetime import datetime, timedelta

from . import db, power, push

CATEGORIES = {
    "jobs": "Search finished or stopped",
    "needs_you": "A search needs you on the laptop",
    "followups": "Follow-ups due (at the time you set)",
    "replies": "Email replies from leads",
    "digest": "Morning summary",
    "email": "Email sending problems",
    "battery": "Laptop battery low",
    "security": "Security: new phone paired, blocked attempts",
}
QUIET_BYPASS = {"security"}
_started = False
_lock = threading.Lock()


def settings():
    s = {"quiet_on": True, "quiet_start": "21:30", "quiet_end": "08:00", "digest_time": "10:00", "digest_on": True,
         "ntfy_on": False, "ntfy_server": "https://ntfy.sh", "ntfy_topic": ""}
    s.update(db.get_setting("notify", {}) or {})
    return s


def _hm(s, default):
    try:
        h, m = str(s).split(":")[:2]
        return int(h) * 60 + int(m)
    except Exception:
        return default


def in_quiet_hours(now=None, s=None):
    s = s or settings()
    if not s.get("quiet_on"):
        return False
    now = now or datetime.now()
    t = now.hour * 60 + now.minute
    a, b = _hm(s["quiet_start"], 21 * 60 + 30), _hm(s["quiet_end"], 8 * 60)
    return (a <= t or t < b) if a > b else (a <= t < b)


def _prefs(d):
    try:
        p = json.loads(d.get("prefs") or "{}")
    except Exception:
        p = {}
    return {k: p.get(k, True) for k in CATEGORIES}


def notify(category, title, body, url="/m/", tag=None, generic=None, exclude=None, only=None, badge=None, wait=False):
    """Send to every paired phone that wants this category. `generic` = text for ntfy (no names/numbers)."""
    s = settings()
    if category not in QUIET_BYPASS and in_quiet_hours(s=s):
        return 0

    def work():
        sent = 0
        rows = db.q("SELECT * FROM devices WHERE revoked_at IS NULL AND push_sub IS NOT NULL")
        for d in rows:
            if (exclude and d["id"] == exclude) or (only and d["id"] != only):
                continue
            if not _prefs(d).get(category, True):
                continue
            try:
                sub = json.loads(d["push_sub"])
            except Exception:
                continue
            res = push.send_webpush(sub, {"title": title, "body": body, "url": url, "tag": tag or category,
                                          "badge": badge, "cat": category},
                                    urgency="high" if category in ("needs_you", "security", "followups") else "normal")
            if res == "ok":
                sent += 1
            elif res == "gone":
                db.x("UPDATE devices SET push_sub=NULL WHERE id=?", (d["id"],))
            else:
                print(f"push to {d['name']}: {res}")
        if s.get("ntfy_on") and s.get("ntfy_topic") and not only:
            base = (db.get_setting("remote", {}) or {}).get("public_url") or ""
            push.send_ntfy(s.get("ntfy_server"), s["ntfy_topic"], title if generic else "LeadDesk",
                           generic or title, click=(base.rstrip("/") + url) if base else None,
                           priority=4 if category in ("needs_you", "security") else 3)
        return sent

    if wait:
        return work()
    threading.Thread(target=work, daemon=True).start()
    return None


def security_alert(title, body, exclude=None):
    notify("security", "🔒 " + title, body, url="/m/#/settings", tag="security", generic=title, exclude=exclude)


# ------------------------------------------------------------------ what happened since last time?
def _state():
    return db.get_setting("notify_state", {}) or {}


def _save_state(st):
    db.set_setting("notify_state", st)


def job_summary(j):
    p = json.loads(j["params"] or "{}") if isinstance(j.get("params"), str) else (j.get("params") or {})
    if j["type"] == "scrape":
        kws = p.get("keywords") or []
        places = [x.get("label") if isinstance(x, dict) else x for x in (p.get("places") or p.get("cities") or [])]
        what = (kws[0] if len(kws) == 1 else f"{len(kws)} keywords")
        where = (places[0] if len(places) == 1 else f"{len(places)} places") if places else ""
        return f"{what}{' in ' + where if where else ''}"
    return {"enrich": "Website enrichment", "crosscheck": "Cross-check", "browsertest": "Browser test",
            "rescore": "Rescore"}.get(j["type"], j["type"])


def job_new_leads(j):
    """Leads added while this job ran (used for 'see the new leads')."""
    if not j.get("started_at"):
        return []
    end = j.get("finished_at") or db.now()
    return db.q("SELECT id, grade FROM leads WHERE created_at>=? AND created_at<=? ORDER BY score DESC",
                (j["started_at"], end))


def _check_jobs(st):
    last = st.get("jobs_at") or db.now()
    rows = db.q("SELECT * FROM jobs WHERE finished_at IS NOT NULL AND finished_at>? AND type IN ('scrape','enrich','crosscheck') "
                "ORDER BY finished_at", (last,))
    for j in rows:
        name = job_summary(j)
        if j["status"] == "done":
            new = job_new_leads(j) if j["type"] == "scrape" else []
            a = sum(1 for x in new if x["grade"] == "A")
            if j["type"] == "scrape":
                body = f"{name}: {j['added'] or 0} new lead(s)" + (f", {a} grade A" if a else "") + \
                       (f" · {j['merged']} updated" if j["merged"] else "")
            else:
                body = f"{name} finished."
            notify("jobs", "✅ Search finished" if j["type"] == "scrape" else "✅ Done", body, url=f"/m/#/job/{j['id']}",
                   tag=f"job{j['id']}", generic=body if j["type"] != "scrape" else f"{j['added'] or 0} new leads found")
        elif j["status"] == "error":
            notify("jobs", "⚠️ Search stopped", f"{name}: {(j['message'] or '')[:120]}", url=f"/m/#/job/{j['id']}",
                   tag=f"job{j['id']}", generic="A search stopped with an error")
        st["jobs_at"] = j["finished_at"]
    # paused = waiting for a human to solve a verification check in the browser window
    paused = db.q("SELECT id, params, type, message FROM jobs WHERE status='paused'")
    told = set(st.get("paused_told") or [])
    for j in paused:
        if j["id"] not in told:
            notify("needs_you", "✋ Your laptop needs you", "A website is showing an “are you human?” check. Solve it in the "
                   "browser window on the laptop within 4 minutes, or the search skips it.", url=f"/m/#/job/{j['id']}",
                   tag=f"job{j['id']}", generic="A search is waiting for a verification check on the laptop")
            told.add(j["id"])
    st["paused_told"] = [i for i in told if i in {j["id"] for j in paused}]


def _check_replies(st):
    top = db.q("SELECT max(id) m FROM activities", one=True)["m"] or 0
    last = st.get("reply_id")
    if last is None:
        st["reply_id"] = top
        return
    rows = db.q("SELECT a.id, a.lead_id, a.outcome, a.subject, l.name FROM activities a JOIN leads l ON l.id=a.lead_id "
                "WHERE a.type='reply' AND a.id>? ORDER BY a.id", (last,))
    if len(rows) == 1:
        r = rows[0]
        neg = r["outcome"] == "negative_reply"
        notify("replies", "✉️ " + ("Opt-out from " if neg else "Reply from ") + r["name"], r["subject"] or "",
               url=f"/m/#/lead/{r['lead_id']}", tag=f"reply{r['lead_id']}", generic="New email reply")
    elif rows:
        notify("replies", f"✉️ {len(rows)} new email replies", ", ".join(r["name"] for r in rows[:4]),
               url="/m/#/replies", tag="replies", generic=f"{len(rows)} new email replies")
    st["reply_id"] = top


def _check_followups(st, now):
    last = st.get("tasks_at") or now.strftime("%Y-%m-%d %H:%M:%S")
    cur = now.strftime("%Y-%m-%d %H:%M:%S")
    rows = db.q("""SELECT t.id, t.title, t.lead_id, t.due_at, l.name, l.phone FROM tasks t LEFT JOIN leads l ON l.id=t.lead_id
                   WHERE t.done=0 AND t.due_at>? AND t.due_at<=? AND coalesce(l.do_not_contact,0)=0 ORDER BY t.due_at""",
                (last, cur))
    st["tasks_at"] = cur
    if not rows:
        return
    if len(rows) <= 3:
        for t in rows:
            nm = t["name"] or "Follow-up"
            notify("followups", "📞 " + t["title"], nm + (" · tap to call" if t["phone"] else ""),
                   url=f"/m/#/lead/{t['lead_id']}" if t["lead_id"] else "/m/#/agenda", tag=f"task{t['id']}",
                   generic="A follow-up is due now")
    else:
        notify("followups", f"📞 {len(rows)} follow-ups due now", ", ".join((t["name"] or t["title"]) for t in rows[:4]) + "…",
               url="/m/#/call", tag="followups", generic=f"{len(rows)} follow-ups due now")


def digest_counts():
    today_end = datetime.now().strftime("%Y-%m-%d 23:59:59")
    today_start = datetime.now().strftime("%Y-%m-%d 00:00:00")
    day_ago = (datetime.now() - timedelta(days=1)).strftime("%Y-%m-%d %H:%M:%S")
    q = lambda sql, a=(): db.q(sql, a, one=True)["n"]  # noqa: E731
    return {
        "due_today": q("SELECT count(*) n FROM tasks WHERE done=0 AND due_at<=?", (today_end,)),
        "overdue": q("SELECT count(*) n FROM tasks WHERE done=0 AND due_at<?", (today_start,)),
        "new_a": q("SELECT count(*) n FROM leads WHERE grade='A' AND created_at>=? AND do_not_contact=0", (day_ago,)),
        "new_leads": q("SELECT count(*) n FROM leads WHERE created_at>=?", (day_ago,)),
        "replies": q("SELECT count(*) n FROM activities WHERE type='reply' AND created_at>=?", (day_ago,)),
        "calls_today": q("SELECT count(*) n FROM activities WHERE type='call' AND created_at>=?", (today_start,)),
        "interested_7d": q("SELECT count(*) n FROM activities WHERE type='call' AND outcome IN ('interested','sample_requested','price_asked') "
                           "AND created_at>=?", ((datetime.now() - timedelta(days=7)).strftime("%Y-%m-%d"),)),
    }


def _check_digest(st, now, s):
    if not s.get("digest_on"):
        return
    day = now.strftime("%Y-%m-%d")
    if st.get("digest_day") == day or now.hour * 60 + now.minute < _hm(s["digest_time"], 600):
        return
    if now.hour * 60 + now.minute > _hm(s["digest_time"], 600) + 180:  # laptop was off at digest time: skip today
        st["digest_day"] = day
        return
    st["digest_day"] = day
    c = digest_counts()
    parts = [f"{c['due_today']} follow-up(s) today" + (f" ({c['overdue']} overdue)" if c["overdue"] else "")]
    if c["new_leads"]:
        parts.append(f"{c['new_leads']} new lead(s)" + (f", {c['new_a']} grade A" if c["new_a"] else ""))
    if c["replies"]:
        parts.append(f"{c['replies']} email repl{'y' if c['replies'] == 1 else 'ies'}")
    notify("digest", "☀️ Good morning — your sales day", " · ".join(parts), url="/m/#/home", tag="digest",
           generic=" · ".join(parts), badge=c["due_today"])


def _check_email_alert(st):
    msg = (db.get_setting("email_alert") or {}).get("msg")
    if msg and msg != st.get("email_alert"):
        notify("email", "⚠️ Email sending paused", msg[:180], url="/m/#/home", tag="emailalert", generic="Email sending paused")
    st["email_alert"] = msg


def _check_battery(st, running):
    b = power.battery()
    if not b:
        return
    low = (not b["plugged"]) and b["percent"] <= 20
    if low and not st.get("battery_told") and (running or power.settings()["keep_awake"] == "always"):
        notify("battery", f"🔋 Laptop battery {b['percent']}%", "Plug the laptop in so LeadDesk stays reachable.",
               url="/m/#/home", tag="battery", generic=f"Laptop battery {b['percent']}%")
        st["battery_told"] = True
    if b["plugged"]:
        st["battery_told"] = False


# ------------------------------------------------------------------ auto-pilot (scheduled searches)
def due_presets(now):
    out = []
    for p in db.q("SELECT * FROM presets WHERE active=1 AND coalesce(days,'')!='' AND coalesce(time,'')!=''"):
        days = {int(d) for d in str(p["days"]).split(",") if d.strip().isdigit()}
        if now.weekday() not in days:
            continue
        at = _hm(p["time"], -1)
        t = now.hour * 60 + now.minute
        if at < 0 or t < at or t > at + 12 * 60:
            continue
        if (p["last_run_at"] or "")[:10] == now.strftime("%Y-%m-%d"):
            continue
        out.append(p)
    return out


def run_preset(p, by="auto-pilot", now=None):
    from . import jobs
    params = json.loads(p["params"] or "{}")
    jid = jobs.create_job("scrape", params)
    db.x("UPDATE presets SET last_run_at=? WHERE id=?", ((now.strftime("%Y-%m-%d %H:%M:%S") if now else db.now()), p["id"]))
    return jid


def _check_presets(now):
    for p in due_presets(now):
        jid = run_preset(p, now=now)
        notify("jobs", "🤖 Auto-pilot started", f"“{p['name']}” is searching now.", url=f"/m/#/job/{jid}", tag=f"job{jid}",
               generic="A scheduled search started")


# ------------------------------------------------------------------ loop
def tick(now=None):
    now = now or datetime.now()
    s = settings()
    st = _state()
    if "tasks_at" not in st:  # first run: start from now, no flood of old events
        st["tasks_at"] = now.strftime("%Y-%m-%d %H:%M:%S")
        st["jobs_at"] = db.now()
    _check_presets(now)
    _check_jobs(st)
    _check_replies(st)
    _check_followups(st, now)
    _check_digest(st, now, s)
    _check_email_alert(st)
    running = db.q("SELECT count(*) n FROM jobs WHERE status IN ('queued','running','paused')", one=True)["n"]
    _check_battery(st, running)
    ka = power.settings()["keep_awake"]
    power.keep_awake(ka == "always" or (ka == "jobs" and running > 0))
    if st.get("pruned") != now.strftime("%Y-%m-%d"):
        from . import remote
        remote.prune()
        st["pruned"] = now.strftime("%Y-%m-%d")
    _save_state(st)


def _loop():
    time.sleep(3)
    while True:
        try:
            tick()
        except Exception:
            traceback.print_exc()
        time.sleep(20)


def start():
    global _started
    with _lock:
        if _started:
            return
        _started = True
        threading.Thread(target=_loop, daemon=True, name="notifier").start()
