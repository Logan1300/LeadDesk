"""Cold email engine: templates (Jinja2 + spintax), sending through YOUR own mailbox over SMTP
(Gmail / Zoho / Outlook / any), multi-step sequences that stop automatically on a reply,
and an IMAP inbox checker that detects replies, "STOP" opt-outs and bounces.
Optional: a local AI model (Ollama, runs on your laptop) writes a personalised opening line."""
import email
import imaplib
import json
import random
import re
import smtplib
import ssl
from datetime import datetime, timedelta
from email.header import decode_header, make_header
from email.message import EmailMessage
from email.utils import make_msgid, parseaddr

from jinja2.sandbox import SandboxedEnvironment

from . import db, scoring
from .library import HOOKS, SEGMENTS

ENV = SandboxedEnvironment(autoescape=False, trim_blocks=False, lstrip_blocks=False)
SPIN_RE = re.compile(r"\{([^{}]*\|[^{}]*)\}")

PRESETS = {
    "gmail": {"smtp_host": "smtp.gmail.com", "smtp_port": 587, "imap_host": "imap.gmail.com", "imap_port": 993},
    "zoho_in": {"smtp_host": "smtp.zoho.in", "smtp_port": 587, "imap_host": "imap.zoho.in", "imap_port": 993},
    "zoho": {"smtp_host": "smtp.zoho.com", "smtp_port": 587, "imap_host": "imap.zoho.com", "imap_port": 993},
    "outlook": {"smtp_host": "smtp.office365.com", "smtp_port": 587, "imap_host": "outlook.office365.com", "imap_port": 993},
    "custom": {},
}

DEFAULT_EMAIL_SETTINGS = {
    "provider": "gmail", "smtp_host": "smtp.gmail.com", "smtp_port": 587, "imap_host": "imap.gmail.com",
    "imap_port": 993, "username": "", "password": "", "from_name": "", "from_email": "", "reply_to": "",
    "daily_limit": 30, "min_gap_sec": 90, "max_gap_sec": 240, "window_start": "10:00", "window_end": "18:30",
    # warm-up: a new mailbox starts low and climbs to daily_limit; sending pauses itself if too many emails bounce
    "ramp_enabled": True, "ramp_start": 15, "ramp_step": 5, "ramp_every_days": 3, "bounce_pause_pct": 5,
    "send_days": [0, 1, 2, 3, 4, 5], "sending_enabled": False, "imap_enabled": True, "check_every_min": 10,
    "optout_text": "P.S. If this isn't relevant for you, just reply \"STOP\" and I won't email again.",
    "default_greeting": "Sir/Ma'am", "bcc_self": False,
}


def email_settings():
    s = dict(DEFAULT_EMAIL_SETTINGS)
    s.update(db.get_setting("email", {}) or {})
    return s


def profile():
    p = {"company": "", "sender_name": "", "phone": "", "email": "", "website": "", "products": "", "city": ""}
    p.update(db.get_setting("profile", {}) or {})
    return p


# ------------------------------------------------------------------ templating
def spin(text, rnd=None):
    rnd = rnd or random
    for _ in range(20):
        new = SPIN_RE.sub(lambda m: rnd.choice(m.group(1).split("|")), text)
        if new == text:
            break
        text = new
    return text


def _first_name(person):
    if not person:
        return None
    p = re.sub(r"^(mr|mrs|ms|dr|shri|smt)\.?\s+", "", person.strip(), flags=re.I)
    return p.split()[0].title() if p else None


def context_for(lead, extra=None):
    es = email_settings()
    hooks = dict(HOOKS)
    hooks.update(db.get_setting("hooks", {}) or {})
    seg = lead.get("segment") or "other"
    first = _first_name(lead.get("contact_person"))
    ctx = {
        "lead": lead, "first_name": first or "", "greet_name": first or es["default_greeting"],
        "company": lead.get("name"), "city": lead.get("city") or "", "segment": seg,
        "segment_label": SEGMENTS.get(seg, {}).get("label", ""), "hook": hooks.get(seg, hooks["other"]),
        "me": profile(), "optout": es["optout_text"], "prev_subject": "", "ai_line": "",
        "today": datetime.now().strftime("%d %b %Y"), "country": lead.get("country") or "India",
    }
    ctx.update(extra or {})
    return ctx


def render(subject_tpl, body_tpl, lead, extra=None, seed=None):
    ctx = context_for(lead, extra)
    if "ai_line" in (body_tpl or "") and not ctx.get("ai_line"):
        ctx["ai_line"] = ai_opening_line(lead) or ""
    rnd = random.Random(seed) if seed is not None else random
    subj = spin(ENV.from_string(subject_tpl or "").render(**ctx), rnd).strip()
    body = spin(ENV.from_string(body_tpl or "").render(**ctx), rnd)
    body = re.sub(r"\n{3,}", "\n\n", body).strip()
    return subj, body


# ------------------------------------------------------------------ local AI (optional, Ollama)
def ai_settings():
    s = {"enabled": False, "url": "http://localhost:11434", "model": "qwen2.5:3b"}
    s.update(db.get_setting("ai", {}) or {})
    return s


def ollama(prompt, max_tokens=220, temperature=0.6):
    import requests
    s = ai_settings()
    if not s["enabled"]:
        return None
    try:
        r = requests.post(s["url"].rstrip("/") + "/api/generate", timeout=120, json={
            "model": s["model"], "prompt": prompt, "stream": False,
            "options": {"num_predict": max_tokens, "temperature": temperature}})
        if r.status_code == 200:
            return (r.json().get("response") or "").strip()
    except Exception:
        return None
    return None


def ai_status():
    import requests
    s = ai_settings()
    try:
        r = requests.get(s["url"].rstrip("/") + "/api/tags", timeout=4)
        models = [m["name"] for m in r.json().get("models", [])]
        return {"reachable": True, "models": models, "model_ok": any(m.startswith(s["model"].split(":")[0]) for m in models)}
    except Exception:
        return {"reachable": False, "models": [], "model_ok": False}


def ai_opening_line(lead):
    info = (lead.get("site_text") or lead.get("description") or "")[:1500]
    if not info:
        return None
    p = profile()
    prompt = (f"You write cold emails for {p['company'] or 'a hing (asafoetida) supplier'} in India.\n"
              f"Write ONE short, specific, friendly opening sentence (max 30 words) for an email to '{lead['name']}'"
              f"{' in ' + lead['city'] if lead.get('city') else ''}, based only on these facts from their website:\n"
              f"\"\"\"{info}\"\"\"\nDo not mention hing yet. Do not use flattery like 'impressed'. Output only the sentence.")
    out = ollama(prompt, 80)
    if out:
        out = out.strip().strip('"').split("\n")[0]
    return out


def ai_rewrite(lead, subject, body, instruction="Make it more personal and concise"):
    info = (lead.get("site_text") or lead.get("description") or "")[:1500]
    prompt = (f"Rewrite this B2B cold email for the business '{lead['name']}' ({lead.get('city') or ''}). "
              f"Instruction: {instruction}. Keep it under 130 words, plain text, keep the signature and the opt-out line. "
              f"Facts about them: {info}\n\nSUBJECT: {subject}\n\n{body}\n\n"
              f"Return in the form:\nSUBJECT: ...\n\n<body>")
    out = ollama(prompt, 400)
    if not out:
        return None
    m = re.match(r"\s*SUBJECT:\s*(.+?)\n+(.*)", out, re.S)
    return (m.group(1).strip(), m.group(2).strip()) if m else (subject, out.strip())


# ------------------------------------------------------------------ sending
def send_email(to, subject, body, in_reply_to=None, references=None):
    s = email_settings()
    if not s["username"] or not s["password"]:
        raise RuntimeError("Email is not set up. Add your SMTP login in Settings → Email.")
    from_email = s["from_email"] or s["username"]
    msg = EmailMessage()
    msg["From"] = f"{s['from_name']} <{from_email}>" if s["from_name"] else from_email
    msg["To"] = to
    msg["Subject"] = subject
    if s.get("reply_to"):
        msg["Reply-To"] = s["reply_to"]
    if s.get("bcc_self"):
        msg["Bcc"] = from_email
    mid = make_msgid(domain=from_email.split("@")[-1])
    msg["Message-ID"] = mid
    if in_reply_to:
        msg["In-Reply-To"] = in_reply_to
        msg["References"] = references or in_reply_to
    msg.set_content(body)
    port = int(s["smtp_port"])
    ctx = ssl.create_default_context()
    if port == 465:
        with smtplib.SMTP_SSL(s["smtp_host"], port, context=ctx, timeout=40) as srv:
            srv.login(s["username"], s["password"])
            srv.send_message(msg)
    else:
        with smtplib.SMTP(s["smtp_host"], port, timeout=40) as srv:
            srv.ehlo()
            if srv.has_extn("starttls"):
                srv.starttls(context=ctx)
                srv.ehlo()
            if s["username"]:
                srv.login(s["username"], s["password"])
            srv.send_message(msg)
    return mid


def sent_today():
    return db.q("SELECT count(*) n FROM email_log WHERE status='sent' AND date(sent_at)=date('now','localtime')", one=True)["n"]


def send_to_lead(lead, subject, body, enrollment_id=None, in_reply_to=None):
    to = lead.get("email")
    if not to:
        raise RuntimeError("Lead has no email address")
    if lead.get("do_not_contact"):
        raise RuntimeError("Lead is marked do-not-contact")
    try:
        mid = send_email(to, subject, body, in_reply_to=in_reply_to)
        db.insert("email_log", {"lead_id": lead["id"], "enrollment_id": enrollment_id, "to_addr": to, "subject": subject,
                                "body": body, "message_id": mid, "status": "sent", "sent_at": db.now()})
        db.log_activity(lead["id"], "email", outcome=None, subject=subject, body=body, meta={"message_id": mid, "to": to})
        db.update("leads", lead["id"], {"last_contacted_at": db.now(), "updated_at": db.now()})
        if lead.get("stage") == "New":
            from .leads import set_stage
            set_stage(lead["id"], "Contacted")
        scoring.rescore(lead["id"])
        return mid
    except Exception as e:
        db.insert("email_log", {"lead_id": lead["id"], "enrollment_id": enrollment_id, "to_addr": to, "subject": subject,
                                "body": body, "status": "error", "error": str(e)[:500], "sent_at": db.now()})
        raise


# ------------------------------------------------------------------ sequences
def pick_template(step, lead):
    tid = step.get("template_id")
    if tid not in (None, "", "auto"):
        t = db.q("SELECT * FROM templates WHERE id=?", (int(tid),), one=True)
        if t:
            return t
    # auto: best intro for the lead's market (India / international) and segment, else a generic intro
    seg = lead.get("segment") or "other"
    intros = templates_for(lead, "email", intro_only=True)
    for t in intros:
        if seg in [x.strip() for x in (t.get("segment") or "").split(",") if x.strip()]:
            return t
    return intros[0] if intros else None


def market_of(lead):
    return "india" if (lead.get("country") or "India") == "India" else "global"


def templates_for(lead, channel, intro_only=False):
    """Templates of a channel that suit the lead's market: market-specific first, then 'any market' ones."""
    m = market_of(lead)
    rows = db.q("SELECT * FROM templates WHERE channel=? ORDER BY id", (channel,))
    if intro_only:
        rows = [t for t in rows if (t["name"] or "").startswith("Intro")]
    exact = [t for t in rows if (t.get("market") or "") == m]
    anym = [t for t in rows if not (t.get("market") or "")]
    return exact + anym or rows


def enroll(sequence_id, lead_ids, start_at=None):
    added, skipped = 0, 0
    start_at = start_at or db.now()
    for lid in lead_ids:
        lead = db.q("SELECT id, email, do_not_contact, email_status FROM leads WHERE id=?", (lid,), one=True)
        if not lead or not lead["email"] or lead["do_not_contact"] or lead["email_status"] == "bounced":
            skipped += 1
            continue
        exists = db.q("SELECT id FROM enrollments WHERE sequence_id=? AND lead_id=?", (sequence_id, lid), one=True)
        if exists:
            skipped += 1
            continue
        db.insert("enrollments", {"sequence_id": sequence_id, "lead_id": lid, "step_index": 0, "next_send_at": start_at,
                                  "status": "active", "created_at": db.now()})
        added += 1
    return added, skipped


def _minutes(hm, default):
    """'9:30' / '09:30' / '930' → minutes after midnight."""
    try:
        txt = str(hm).strip().replace(".", ":")
        if ":" not in txt and txt.isdigit():
            txt = txt[:-2] + ":" + txt[-2:] if len(txt) > 2 else txt + ":00"
        h, m = txt.split(":")[:2]
        return int(h) * 60 + int(m)
    except Exception:
        return default


def _in_window(s, now):
    if now.weekday() not in [int(d) for d in s["send_days"]]:
        return False
    cur = now.hour * 60 + now.minute
    return _minutes(s["window_start"], 600) <= cur <= _minutes(s["window_end"], 1110)


def effective_limit(s=None):
    """Today's limit: with warm-up on, start at ramp_start and add ramp_step every ramp_every_days days of sending."""
    s = s or email_settings()
    target = int(s["daily_limit"])
    if not s.get("ramp_enabled"):
        return target
    first = db.q("SELECT min(sent_at) d FROM email_log WHERE status='sent'", one=True)["d"]
    if not first:
        return min(target, int(s["ramp_start"]))
    days = (datetime.now() - datetime.strptime(first[:10], "%Y-%m-%d")).days
    return min(target, int(s["ramp_start"]) + int(s["ramp_step"]) * (days // max(1, int(s["ramp_every_days"]))))


def bounce_rate(last=50):
    rows = db.q("""SELECT g.to_addr, l.email_status FROM email_log g LEFT JOIN leads l ON l.id=g.lead_id
                   WHERE g.status='sent' ORDER BY g.id DESC LIMIT ?""", (last,))
    if len(rows) < 20:
        return 0.0, len(rows)
    bad = sum(1 for r in rows if r["email_status"] == "bounced")
    return 100.0 * bad / len(rows), len(rows)


def set_alert(msg):
    db.set_setting("email_alert", {"msg": msg, "at": db.now()} if msg else None)


def pause_sending(reason):
    cur = db.get_setting("email", {}) or {}
    cur["sending_enabled"] = False
    db.set_setting("email", cur)
    set_alert(reason)


_state = {"next_allowed": datetime.min, "last_imap": datetime.min}
_inbox_lock = __import__("threading").Lock()


def tick(force=False):
    """Called every ~20s by the background thread. Sends at most one sequence email per call."""
    s = email_settings()
    now = datetime.now()
    out = {"sent": 0}
    if s.get("imap_enabled") and s.get("username") and now - _state["last_imap"] > timedelta(minutes=int(s["check_every_min"])):
        _state["last_imap"] = now
        try:
            out["inbox"] = check_inbox()
        except Exception as e:
            out["inbox_error"] = str(e)
    if not s.get("sending_enabled") and not force:
        return out
    if not force and (not _in_window(s, now) or now < _state["next_allowed"]):
        return out
    if sent_today() >= effective_limit(s):
        out["limit_reached"] = True
        return out
    rate, n = bounce_rate()
    if rate > float(s.get("bounce_pause_pct") or 5):
        pause_sending(f"Sending paused automatically: {rate:.0f}% of your last {n} emails bounced. "
                      f"Clean up bad addresses (filter Leads by email status) before switching sending back on.")
        out["error"] = "paused: high bounce rate"
        return out
    due = db.q("""SELECT e.*, l.score FROM enrollments e JOIN leads l ON l.id=e.lead_id JOIN sequences s ON s.id=e.sequence_id
                  WHERE e.status='active' AND s.active=1 AND e.next_send_at<=? ORDER BY l.score DESC, e.next_send_at LIMIT 1""",
               (now.strftime("%Y-%m-%d %H:%M:%S"),))
    if not due:
        return out
    en = due[0]
    lead = db.q("SELECT * FROM leads WHERE id=?", (en["lead_id"],), one=True)
    seq = db.q("SELECT * FROM sequences WHERE id=?", (en["sequence_id"],), one=True)
    steps = json.loads(seq["steps"] or "[]")
    from .leads import IN_CONVERSATION
    if not lead or lead["do_not_contact"] or not lead["email"] or lead["email_status"] == "bounced" \
            or lead["stage"] in IN_CONVERSATION:
        db.update("enrollments", en["id"], {"status": "stopped"})
        return out
    if en["step_index"] >= len(steps):
        db.update("enrollments", en["id"], {"status": "completed"})
        return out
    step = steps[en["step_index"]]
    tpl = pick_template(step, lead)
    if not tpl:
        db.update("enrollments", en["id"], {"status": "error"})
        return out
    try:
        subj, body = render(tpl["subject"], tpl["body"], lead, {"prev_subject": en.get("last_subject") or ""})
    except Exception as e:
        db.update("enrollments", en["id"], {"status": "error"})
        db.log_activity(lead["id"], "system", subject="Email template error", body=str(e)[:300])
        return out
    try:
        mid = send_to_lead(lead, subj, body, enrollment_id=en["id"], in_reply_to=en.get("thread_message_id"))
    except smtplib.SMTPAuthenticationError:
        pause_sending("Sending paused: your mailbox rejected the login. Check the app password in Settings → Email.")
        out["error"] = "login failed"
        return out
    except (smtplib.SMTPRecipientsRefused, smtplib.SMTPDataError) as e:
        # this address is the problem: mark it, move on to the next lead
        db.update("enrollments", en["id"], {"status": "bounced"})
        db.update("leads", lead["id"], {"email_status": "bounced"})
        db.log_activity(lead["id"], "system", subject="Email rejected", body=str(e)[:300])
        scoring.rescore(lead["id"])
        _state["next_allowed"] = now + timedelta(seconds=int(s["min_gap_sec"]))
        out["error"] = str(e)
        return out
    except Exception as e:
        # network / server trouble: keep the lead in the sequence and try again in 15 minutes
        _state["next_allowed"] = now + timedelta(minutes=15)
        set_alert(f"Couldn't send email ({str(e)[:120]}). Retrying automatically every 15 minutes.")
        out["error"] = str(e)
        return out
    if (db.get_setting("email_alert") or {}).get("msg", "").startswith("Couldn't send"):
        set_alert(None)
    nxt = en["step_index"] + 1
    upd = {"step_index": nxt, "last_sent_at": db.now(), "last_subject": en.get("last_subject") or subj,
           "thread_message_id": en.get("thread_message_id") or mid}
    if nxt >= len(steps):
        upd["status"] = "completed"
        upd["next_send_at"] = None
    else:
        gap = max(1, int(steps[nxt].get("day", 0)) - int(step.get("day", 0)))
        upd["next_send_at"] = (now + timedelta(days=gap)).strftime("%Y-%m-%d %H:%M:%S")
    db.update("enrollments", en["id"], upd)
    _state["next_allowed"] = now + timedelta(seconds=random.randint(int(s["min_gap_sec"]), max(int(s["min_gap_sec"]), int(s["max_gap_sec"]))))
    out["sent"] = 1
    return out


# ------------------------------------------------------------------ inbox (replies, STOP, bounces)
def _dec(v):
    try:
        return str(make_header(decode_header(v or "")))
    except Exception:
        return v or ""


def _body_text(msg):
    if msg.is_multipart():
        for part in msg.walk():
            if part.get_content_type() == "text/plain" and "attachment" not in str(part.get("Content-Disposition", "")):
                try:
                    return part.get_payload(decode=True).decode(part.get_content_charset() or "utf-8", "replace")
                except Exception:
                    continue
        for part in msg.walk():
            if part.get_content_type() in ("message/delivery-status", "text/html"):
                try:
                    p = part.get_payload(decode=True)
                    if p:
                        return re.sub(r"<[^>]+>", " ", p.decode("utf-8", "replace"))
                    return str(part.get_payload())
                except Exception:
                    continue
        return ""
    try:
        return msg.get_payload(decode=True).decode(msg.get_content_charset() or "utf-8", "replace")
    except Exception:
        return str(msg.get_payload())


STOP_RX = re.compile(r"^\s*(stop|unsubscribe|remove( me)?|not interested|no thanks|don'?t (email|contact))\b", re.I)
BOUNCE_FROM = re.compile(r"mailer-daemon|postmaster|mail delivery", re.I)
BOUNCE_SUBJ = re.compile(r"undeliver|delivery status notification|failure notice|returned mail|delivery failed|mail delivery failed|could not be delivered", re.I)


def check_inbox(days=7):
    with _inbox_lock:
        return _check_inbox(days)


def _check_inbox(days):
    from .leads import set_stage
    from .utils import FREE_MAIL
    s = email_settings()
    seen_list = list(db.get_setting("imap_seen", []) or [])
    seen = set(seen_list)
    res = {"replies": 0, "bounces": 0, "optouts": 0}
    me = (s.get("from_email") or s.get("username") or "").lower()
    rows = db.q("SELECT id, lower(email) e, lower(email2) e2 FROM leads WHERE email IS NOT NULL OR email2 IS NOT NULL")
    by_addr, by_domain = {}, {}
    for r in rows:
        for e in (r["e"], r["e2"]):
            if e:
                by_addr.setdefault(e, r["id"])
                dom = e.split("@")[-1]
                if dom not in FREE_MAIL:
                    by_domain.setdefault(dom, r["id"])
    M = imaplib.IMAP4_SSL(s["imap_host"], int(s["imap_port"]), timeout=40)
    try:
        M.login(s["username"], s["password"])
        M.select("INBOX", readonly=True)
        since = (datetime.now() - timedelta(days=days)).strftime("%d-%b-%Y")
        typ, data = M.search(None, f'(SINCE "{since}")')
        for i in (data[0] or b"").split()[-400:]:
            # headers first (cheap); the full message only when it matters
            typ, hd = M.fetch(i, "(BODY.PEEK[HEADER.FIELDS (FROM SUBJECT MESSAGE-ID DATE)])")
            if not hd or not hd[0] or not isinstance(hd[0], tuple):
                continue
            h = email.message_from_bytes(hd[0][1])
            mid = (h.get("Message-ID") or f"{h.get('Date')}|{h.get('From')}").strip()
            if mid in seen:
                continue
            seen.add(mid)
            seen_list.append(mid)
            frm = parseaddr(h.get("From", ""))[1].lower()
            subj = _dec(h.get("Subject"))
            is_bounce = bool(BOUNCE_FROM.search(frm) or BOUNCE_SUBJ.search(subj))
            lid = by_addr.get(frm) or (by_domain.get(frm.split("@")[-1]) if frm and frm != me else None)
            if not is_bounce and not lid:
                continue
            typ, md = M.fetch(i, "(BODY.PEEK[])")
            if not md or not md[0] or not isinstance(md[0], tuple):
                continue
            body = _body_text(email.message_from_bytes(md[0][1]))
            if is_bounce:
                low = body.lower()
                for addr, blid in by_addr.items():
                    if addr and addr in low:
                        db.update("leads", blid, {"email_status": "bounced"})
                        db.x("UPDATE enrollments SET status='bounced' WHERE lead_id=? AND status='active'", (blid,))
                        db.log_activity(blid, "system", subject="Email bounced", body=f"{addr} bounced")
                        scoring.rescore(blid)
                        res["bounces"] += 1
                        break
                continue
            first = "\n".join(l for l in body.splitlines() if not l.startswith(">"))[:3000]
            if STOP_RX.search(first.strip()[:60]):
                db.update("leads", lid, {"do_not_contact": 1})
                db.x("UPDATE enrollments SET status='unsubscribed' WHERE lead_id=? AND status='active'", (lid,))
                db.log_activity(lid, "reply", outcome="negative_reply", subject=subj, body=first[:1500],
                                meta={"message_id": mid, "optout": True, "from": frm})
                res["optouts"] += 1
            else:
                db.x("UPDATE enrollments SET status='replied' WHERE lead_id=? AND status='active'", (lid,))
                db.log_activity(lid, "reply", outcome="replied", subject=subj, body=first[:1500],
                                meta={"message_id": mid, "from": frm})
                db.insert("tasks", {"lead_id": lid, "title": f"Reply received: {subj[:80]}", "type": "email",
                                    "due_at": db.now(), "created_at": db.now()})
                lead = db.q("SELECT stage FROM leads WHERE id=?", (lid,), one=True)
                if lead and lead["stage"] in ("New", "Contacted"):
                    set_stage(lid, "Follow-up", "Replied to your email")
                res["replies"] += 1
            scoring.rescore(lid)
    finally:
        try:
            M.logout()
        except Exception:
            pass
        db.set_setting("imap_seen", seen_list[-5000:])
    return res


def test_connection():
    s = email_settings()
    out = {}
    try:
        port = int(s["smtp_port"])
        ctx = ssl.create_default_context()
        if port == 465:
            srv = smtplib.SMTP_SSL(s["smtp_host"], port, context=ctx, timeout=20)
        else:
            srv = smtplib.SMTP(s["smtp_host"], port, timeout=20)
            srv.ehlo()
            if srv.has_extn("starttls"):
                srv.starttls(context=ctx)
        srv.login(s["username"], s["password"])
        srv.quit()
        out["smtp"] = "ok"
    except Exception as e:
        out["smtp"] = f"failed: {e}"
    if s.get("imap_enabled"):
        try:
            M = imaplib.IMAP4_SSL(s["imap_host"], int(s["imap_port"]), timeout=20)
            M.login(s["username"], s["password"])
            M.logout()
            out["imap"] = "ok"
        except Exception as e:
            out["imap"] = f"failed: {e}"
    return out
