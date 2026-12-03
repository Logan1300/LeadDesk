"""Offline tests for follow-up scheduling, call streaks, email window / warm-up and template rendering."""
import os, sys, tempfile
from datetime import datetime
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["LEADDESK_DB"] = os.path.join(tempfile.mkdtemp(), "t.db")
os.environ["LEADDESK_NO_BROWSER"] = "1"
import app as A
from core import seed, db, emailer, leads
seed.seed()
C = A.app.test_client()


def test_followup_slots():
    tue_morning = datetime(2026, 11, 3, 10, 15)          # Tuesday
    assert A.followup_time("no_answer", tue_morning) == datetime(2026, 11, 3, 16, 0)
    tue_eve = datetime(2026, 11, 3, 16, 30)
    assert A.followup_time("no_answer", tue_eve) == datetime(2026, 11, 4, 10, 0)
    sat_eve = datetime(2026, 11, 7, 17, 0)               # Saturday → skips Sunday
    assert A.followup_time("switched_off", sat_eve) == datetime(2026, 11, 9, 10, 0)
    assert A.followup_time("busy", datetime(2026, 11, 3, 11, 0)) == datetime(2026, 11, 3, 13, 0)
    assert A.followup_time("interested", tue_morning) == datetime(2026, 11, 4, 16, 0)   # playbook: next day, afternoon
    assert A.followup_time("not_interested", tue_morning) is None


def _lead(name, **kw):
    r = C.post("/api/leads", json={"name": name, "phone": kw.pop("phone", "98111 22233"), "city": "Delhi", **kw}).get_json()
    return r["id"]


def _log(lid, **body):
    return C.post(f"/api/leads/{lid}/activity", json={"type": "call", **body}).get_json()["lead"]


def test_unanswered_streak_and_parking():
    lid = _lead("Streak Test Foods", phone="98111 00001")
    db.update("leads", lid, {"grade": "A"})              # an A lead: 6 tries, rest, 2 more, stop
    for i in range(5):
        l = _log(lid, outcome="no_answer")
    assert l["call_attempts"] == 5 and l["plan"]["label"].startswith("A plan · try 6 of 6")
    assert any(t["type"] == "whatsapp" and not t["done"] for t in l["tasks"])   # WhatsApp intro after the 2nd miss
    l = _log(lid, outcome="no_answer")                    # 6th in a row → rests, count starts again
    assert l["call_attempts"] == 0 and l["plan_status"] == "resting"
    open_calls = [t for t in l["tasks"] if not t["done"] and t["type"] == "call"]
    assert len(open_calls) == 1 and "rest over" in open_calls[0]["title"]
    _log(lid, outcome="no_answer")
    l = _log(lid, outcome="no_answer")                    # both tries after the rest unanswered → stop
    assert l["plan_status"] == "stopped" and not [t for t in l["tasks"] if not t["done"] and t["type"] == "call"]
    l = _log(lid, outcome="call_back")                    # answered → plan resets, one follow-up only
    assert l["call_attempts"] == 0 and l["plan_status"] == "" and sum(1 for t in l["tasks"] if not t["done"] and t["type"] == "call") == 1


def test_wrong_number_without_backup_leaves_queue():
    lid = _lead("Wrong Number Traders", phone="98111 00002")
    l = _log(lid, outcome="wrong_number")
    assert l["phone"] is None and "Wrong number" in (l["notes"] or "")


def test_interested_stops_email_sequence():
    lid = _lead("Seq Stop Spices", phone="98111 00003", email="buy@seqstop.in")
    sid = db.q("SELECT id FROM sequences LIMIT 1", one=True)["id"]
    emailer.enroll(sid, [lid])
    _log(lid, outcome="interested")
    assert db.q("SELECT status FROM enrollments WHERE lead_id=?", (lid,), one=True)["status"] == "stopped"


def test_not_interested_does_not_unwin():
    lid = _lead("Won Customer", phone="98111 00004")
    leads.set_stage(lid, "Won")
    l = _log(lid, outcome="not_interested")
    assert l["stage"] == "Won"


def test_manual_task_survives_new_followup():
    lid = _lead("Task Keep Co", phone="98111 00005")
    C.post("/api/tasks", json={"lead_id": lid, "title": "Send rate list"})
    l = _log(lid, outcome="call_back")
    assert "Send rate list" in [t["title"] for t in l["tasks"] if not t["done"]]


def test_email_window_and_warmup():
    s = dict(emailer.email_settings(), window_start="9:30", window_end="18:30", send_days=[0, 1, 2, 3, 4, 5])
    assert emailer._in_window(s, datetime(2026, 11, 3, 10, 0))
    assert not emailer._in_window(s, datetime(2026, 11, 3, 9, 0))
    assert not emailer._in_window(s, datetime(2026, 11, 8, 11, 0))   # Sunday
    assert emailer.effective_limit(dict(s, daily_limit=30, ramp_enabled=True)) == 15
    assert emailer.effective_limit(dict(s, daily_limit=30, ramp_enabled=False)) == 30


def test_templates_render_every_lead_type():
    for name, country, cat in (("Sharma Masala", "India", "Spice manufacturer"), ("Leicester Spice", "United Kingdom", "Indian grocery store")):
        lid = _lead(name, phone="+44 116 251 0099" if country != "India" else "98111 00006", country=country, category=cat)
        lead = db.q("SELECT * FROM leads WHERE id=?", (lid,), one=True)
        for t in db.q("SELECT * FROM templates"):
            subj, body = emailer.render(t["subject"] or "", t["body"] or "", lead)
            assert "{{" not in body and "{%" not in body and "|" not in subj, (t["name"], subj)
        assert emailer.pick_template({"template_id": "auto"}, lead)["market"] == ("india" if country == "India" else "global")


def test_excel_numbers_import():
    import io
    from openpyxl import Workbook
    wb = Workbook(); ws = wb.active; ws.append(["Company", "Mobile", "City"]); ws.append(["Excel Float Co", 9810012399.0, "Delhi"])
    bio = io.BytesIO(); wb.save(bio); bio.seek(0)
    r = C.post("/api/import", data={"file": (bio, "x.xlsx")}, content_type="multipart/form-data").get_json()
    assert r["added"] == 1
    assert db.q("SELECT phone FROM leads WHERE name='Excel Float Co'", one=True)["phone"] == "+919810012399"


def test_send_failures_do_not_break_sequences():
    import smtplib
    lid = _lead("Net Fail Foods", phone="98111 00007", email="buy@netfail.in")
    sid = db.q("SELECT id FROM sequences LIMIT 1", one=True)["id"]
    db.x("UPDATE enrollments SET status='stopped'")
    emailer.enroll(sid, [lid])
    db.set_setting("email", {**(db.get_setting("email") or {}), "username": "me@x.in", "password": "p", "sending_enabled": True})
    orig = emailer.send_email
    try:
        emailer.send_email = lambda *a, **k: (_ for _ in ()).throw(OSError("network down"))
        emailer._state["next_allowed"] = datetime.min
        out = emailer.tick(force=True)
        assert "network" in out["error"]
        assert db.q("SELECT status FROM enrollments WHERE lead_id=?", (lid,), one=True)["status"] == "active"
        emailer.send_email = lambda *a, **k: (_ for _ in ()).throw(smtplib.SMTPAuthenticationError(535, b"bad"))
        emailer.tick(force=True)
        assert not emailer.email_settings()["sending_enabled"] and "login" in db.get_setting("email_alert")["msg"]
        emailer.send_email = lambda *a, **k: "<id@x>"
        assert emailer.tick(force=True)["sent"] == 1
    finally:
        emailer.send_email = orig


def test_inbox_reply_from_colleague_same_domain():
    import imaplib
    from email.message import EmailMessage
    lid = _lead("Domain Reply Pvt Ltd", phone="98111 00008", email="info@domainreply.in")
    m = EmailMessage(); m["From"] = "Rakesh <rakesh@domainreply.in>"; m["Subject"] = "Re: hing"; m["Message-ID"] = "<r1@x>"
    m.set_content("Please send 1 kg sample")
    class Fake:
        def __init__(s, *a, **k): pass
        def login(s, *a): pass
        def select(s, *a, **k): return "OK", [b"1"]
        def search(s, *a): return "OK", [b"1"]
        def fetch(s, i, q): return "OK", [(b"x", m.as_bytes())]
        def logout(s): pass
    orig = imaplib.IMAP4_SSL
    imaplib.IMAP4_SSL = Fake
    try:
        assert emailer.check_inbox()["replies"] == 1
        assert emailer.check_inbox()["replies"] == 0          # not counted twice
    finally:
        imaplib.IMAP4_SSL = orig
    l = db.q("SELECT stage FROM leads WHERE id=?", (lid,), one=True)
    assert l["stage"] == "Follow-up"


if __name__ == "__main__":
    for n, f in list(globals().items()):
        if n.startswith("test_"):
            f(); print("PASS", n)
