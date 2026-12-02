"""Security and phone-app tests: the remote gate (Cloudflare Access token, device keys, allow-list, rate limits,
CSRF / DNS-rebinding), pairing, offline-replay protection, push encryption, notifications and auto-pilot."""
import json
import os
import sys
import tempfile
import time
from datetime import datetime, timedelta

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault("LEADDESK_DB", os.path.join(tempfile.mkdtemp(), "t.db"))
os.environ["LEADDESK_NO_BROWSER"] = "1"
import jwt  # noqa: E402
import pytest  # noqa: E402
from cryptography.hazmat.primitives.asymmetric import rsa, ec  # noqa: E402

import app as A  # noqa: E402
from core import db, notifier, push, qr, remote, seed  # noqa: E402

seed.seed()
C = A.app.test_client()
TEAM, AUD = "hingco", "a" * 64
RSA_KEY = rsa.generate_private_key(public_exponent=65537, key_size=2048)
OTHER_KEY = rsa.generate_private_key(public_exponent=65537, key_size=2048)


class _FakeJwks:
    def get_signing_key_from_jwt(self, token):
        class K:
            key = RSA_KEY.public_key()
        return K()


def access_token(aud=AUD, iss=f"https://{TEAM}.cloudflareaccess.com", exp=3600, key=RSA_KEY, email="owner@hing.in"):
    now = int(time.time())
    return jwt.encode({"aud": [aud], "iss": iss, "iat": now, "exp": now + exp, "email": email}, key, algorithm="RS256")


def cf(token=None, ip="203.0.113.7", device=None, **extra):
    h = {"Host": "leads.hing.in", "Cf-Ray": "8a1b2c-BOM", "Cf-Connecting-Ip": ip, "Cf-Ipcountry": "IN",
         "Cf-Access-Jwt-Assertion": token if token is not None else access_token()}
    if device:
        h["Authorization"] = "Bearer " + device
    h.update(extra)
    return h


@pytest.fixture(autouse=True)
def cloudflare_on():
    db.set_setting("remote", {"mode": "cloudflare", "public_url": "https://leads.hing.in", "cf_team": TEAM, "cf_aud": AUD})
    remote._jwks[TEAM] = _FakeJwks()
    remote._blocked.clear()
    remote._fails.clear()
    yield


def paired_token(name="Test phone"):
    code, _ = remote.start_pairing()
    r = C.post("/api/m/pair", json={"code": code, "name": name}, headers=cf())
    assert r.status_code == 200, r.get_json()
    return r.get_json()["token"]


# ---------------------------------------------------------------- local browser stays as before
def test_local_desktop_still_works():
    assert C.get("/api/meta").status_code == 200
    assert C.get("/").status_code == 200
    assert C.post("/api/leads", json={"name": "Local Masala", "phone": "9811100011"}).status_code == 200


def test_other_websites_cannot_write_through_your_browser():
    r = C.post("/api/leads", json={"name": "CSRF"}, headers={"Origin": "https://evil.example"})
    assert r.status_code == 403
    r = C.post("/api/leads", json={"name": "CSRF"}, headers={"Sec-Fetch-Site": "cross-site"})
    assert r.status_code == 403
    assert C.post("/api/leads", json={"name": "Same origin ok"}, headers={"Origin": "http://localhost:5577"}).status_code == 200
    # the bookmarklet capture endpoint is meant to accept other sites
    assert C.options("/api/capture", headers={"Origin": "https://www.indiamart.com"}).status_code == 200


def test_dns_rebinding_is_treated_as_remote():
    db.set_setting("remote", {"mode": "off"})
    assert C.get("/api/leads", headers={"Host": "evil.example:5577"}).status_code == 403


# ---------------------------------------------------------------- layer 1: switch
def test_remote_off_blocks_everything():
    db.set_setting("remote", {"mode": "off"})
    for path in ("/api/leads", "/m/", "/api/m/ping", "/"):
        assert C.get(path, headers=cf()).status_code == 403, path


# ---------------------------------------------------------------- layer 2: Cloudflare Access
def test_access_token_required_and_verified():
    tok = paired_token()
    assert C.get("/api/m/status", headers=cf(device=tok)).status_code == 200
    bad = [access_token(aud="someone-else"), access_token(iss="https://evil.cloudflareaccess.com"),
           access_token(exp=-300), access_token(key=OTHER_KEY), "", "not.a.jwt"]
    for t in bad:
        remote._fails.clear()
        assert C.get("/api/m/status", headers=cf(token=t, device=tok)).status_code == 403, t[:20]
    h = cf(device=tok)
    h.pop("Cf-Access-Jwt-Assertion")
    assert C.get("/api/m/status", headers=h).status_code == 403  # no Cloudflare login token → refused


def test_app_shell_public_but_data_needs_device():
    assert C.get("/m/", headers=cf()).status_code == 200
    assert C.get("/m/manifest.webmanifest", headers=cf()).status_code == 200
    assert C.get("/api/leads", headers=cf()).status_code == 401
    assert C.get("/", headers=cf()).status_code == 302
    assert C.get("/static/app.js", headers=cf()).status_code == 401  # desktop app not exposed


# ---------------------------------------------------------------- layer 3: pairing & device keys
def test_pairing_flow_and_limits():
    code, _ = remote.start_pairing()
    for _ in range(4):
        assert C.post("/api/m/pair", json={"code": "WRONGCOD"}, headers=cf()).status_code == 400
    assert C.post("/api/m/pair", json={"code": code}, headers=cf()).status_code == 200  # 5th try, right code
    assert C.post("/api/m/pair", json={"code": code}, headers=cf()).status_code == 400  # single use
    code, _ = remote.start_pairing()
    for _ in range(5):
        C.post("/api/m/pair", json={"code": "WRONGCOD"}, headers=cf())
    assert C.post("/api/m/pair", json={"code": code}, headers=cf()).status_code == 400  # burned after 5 wrong tries
    code, _ = remote.start_pairing()
    remote._pairing["expires"] = time.time() - 1
    assert C.post("/api/m/pair", json={"code": code}, headers=cf()).status_code == 400  # expired


def test_device_key_stored_hashed_and_revocable():
    tok = paired_token("Revoke me")
    row = db.q("SELECT * FROM devices WHERE name='Revoke me'", one=True)
    assert tok not in json.dumps(row) and row["token_hash"] == remote._hash(tok)
    assert C.get("/api/leads", headers=cf(device=tok)).status_code == 200
    remote.revoke(row["id"])
    assert C.get("/api/leads", headers=cf(device=tok)).status_code == 401
    assert C.get("/api/leads", headers=cf(device="ld_" + "x" * 43)).status_code == 401


def test_phone_can_sign_itself_out():
    tok = paired_token()
    assert C.post("/api/m/logout", headers=cf(device=tok)).status_code == 200
    assert C.get("/api/m/status", headers=cf(device=tok)).status_code == 401


# ---------------------------------------------------------------- layer 4: allow-list
def test_laptop_only_actions_refused_from_phone():
    tok = paired_token()
    lid = C.post("/api/leads", json={"name": "Keep Me Traders", "phone": "9811100022"}).get_json()["id"]
    h = cf(device=tok)
    refused = [("get", "/api/backup"), ("post", "/api/restore"), ("get", "/api/settings"), ("post", "/api/settings/email"),
               ("delete", f"/api/leads/{lid}"), ("post", "/api/import"), ("get", "/api/m/admin"),
               ("post", "/api/m/admin/pair"), ("get", "/static/app.js"), ("post", "/api/email/test"),
               ("delete", "/api/templates/1"), ("post", "/api/duplicates/merge")]
    for meth, path in refused:
        assert getattr(C, meth)(path, headers=h, json={}).status_code == 403, path
    assert C.post("/api/leads/bulk", json={"ids": [lid], "action": "delete"}, headers=h).status_code == 403
    assert C.post("/api/leads/bulk", json={"all_matching": True, "action": "stage", "value": "Lost"}, headers=h).status_code == 403
    assert db.q("SELECT id FROM leads WHERE id=?", (lid,), one=True)
    # what the phone needs works
    assert C.post("/api/leads/bulk", json={"ids": [lid], "action": "star", "value": 1}, headers=h).status_code == 200
    assert C.get(f"/api/leads/{lid}", headers=h).status_code == 200
    assert C.post(f"/api/leads/{lid}/activity", json={"type": "note", "body": "hi"}, headers=h).status_code == 200


# ---------------------------------------------------------------- rate limiting & audit log
def test_brute_force_gets_blocked_and_logged():
    ip = "198.51.100.66"
    for _ in range(remote.FAIL_LIMIT):
        C.get("/api/leads", headers=cf(ip=ip, device="ld_guess"))
    assert C.get("/api/leads", headers=cf(ip=ip, device="ld_guess")).status_code == 429
    tok = paired_token()
    assert C.get("/api/leads", headers=cf(ip=ip, device=tok)).status_code == 429  # whole network blocked for a while
    assert C.get("/api/leads", headers=cf(ip="198.51.100.67", device=tok)).status_code == 200
    n = db.q("SELECT count(*) n FROM remote_log WHERE ip=? AND status=401", (ip,), one=True)["n"]
    assert n >= remote.FAIL_LIMIT


def test_offline_replay_applied_once():
    tok = paired_token()
    lid = C.post("/api/leads", json={"name": "Replay Foods", "phone": "9811100033"}).get_json()["id"]
    h = cf(device=tok, **{"X-Request-Id": "req-123-abc"})
    for _ in range(3):
        r = C.post(f"/api/leads/{lid}/activity", json={"type": "call", "outcome": "interested", "body": "x"}, headers=h)
        assert r.status_code == 200
    n = db.q("SELECT count(*) n FROM activities WHERE lead_id=? AND type='call'", (lid,), one=True)["n"]
    assert n == 1


def test_tailscale_mode():
    db.set_setting("remote", {"mode": "tailscale", "public_url": "https://laptop.tail1.ts.net", "ts_user": "me@gmail.com"})
    code, _ = remote.start_pairing()
    ts = {"Host": "laptop.tail1.ts.net", "X-Forwarded-For": "100.64.0.5", "Tailscale-User-Login": "me@gmail.com"}
    r = C.post("/api/m/pair", json={"code": code}, headers=ts)
    assert r.status_code == 200
    tok = r.get_json()["token"]
    assert C.get("/api/leads", headers={**ts, "Authorization": "Bearer " + tok}).status_code == 200
    assert C.get("/api/leads", headers={**ts, "Tailscale-User-Login": "x@y.z", "Authorization": "Bearer " + tok}).status_code == 403


# ---------------------------------------------------------------- push
def test_webpush_matches_rfc8291_vector():
    priv = ec.derive_private_key(int.from_bytes(push.unb64u("yfWPiYE-n46HLnH0KqZOF1fJJU3MYrct3AELtAQ-oRw"), "big"), ec.SECP256R1())
    out = push.encrypt(b"When I grow up, I want to be a watermelon",
                       "BCVxsr7N_eNgVRqvHtD0zTZsEc6-VV-JvLexhqUzORcxaOzi6-AYWXvTBHm4bjyPjs7Vd8pZGH6SRpkNtoIAiw4",
                       "BTBZMqHH6r4Tts7J_aSIgg", _sender_private=priv, _salt=push.unb64u("DGv6ra1nlYgDCS1FRnbzlw"))
    assert push.b64u(out) == ("DGv6ra1nlYgDCS1FRnbzlwAAEABBBP4z9KsN6nGRTbVYI_c7VJSPQTBtkgcy27mlmlMoZIIgDll6e3vCYLocInmYWAmS6TlzAC8wEqKK6PBru3jl7A_"
                              "yl95bQpu6cVPTpK4Mqgkf1CXztLVBSt2Ks3oZwbuwXPXLWyouBWLVWGNWQexSgSxsj_Qulcy4a-fN")


def test_vapid_signature_verifies():
    keys = push.vapid_keys()
    hdr = push.vapid_auth("https://fcm.googleapis.com/fcm/send/abc", keys)
    tok = hdr.split("t=")[1].split(",")[0]
    pub = ec.EllipticCurvePublicKey.from_encoded_point(ec.SECP256R1(), push.unb64u(keys["public"]))
    claims = jwt.decode(tok, pub, algorithms=["ES256"], audience="https://fcm.googleapis.com")
    assert claims["sub"].startswith("mailto:") and claims["exp"] > time.time()


def test_notify_respects_prefs_and_cleans_dead_subscriptions(monkeypatch):
    sent = []
    monkeypatch.setattr(push, "send_webpush", lambda sub, data, **kw: sent.append((sub["endpoint"], data)) or
                        ("gone" if "dead" in sub["endpoint"] else "ok"))
    db.x("UPDATE devices SET push_sub=NULL")
    db.set_setting("notify", {"quiet_on": False})
    sub = lambda e: json.dumps({"endpoint": e, "keys": {"p256dh": "x", "auth": "y"}})  # noqa: E731
    a = db.insert("devices", {"name": "A", "token_hash": "h1" + str(time.time()), "push_sub": sub("https://push/a"), "prefs": "{}"})
    db.insert("devices", {"name": "B", "token_hash": "h2" + str(time.time()), "push_sub": sub("https://push/b"), "prefs": '{"replies": false}'})
    d = db.insert("devices", {"name": "D", "token_hash": "h3" + str(time.time()), "push_sub": sub("https://push/dead"), "prefs": "{}"})
    assert notifier.notify("replies", "t", "b", wait=True) == 1
    assert {e for e, _ in sent} == {"https://push/a", "https://push/dead"}
    assert db.q("SELECT push_sub FROM devices WHERE id=?", (d,), one=True)["push_sub"] is None
    db.set_setting("notify", {"quiet_on": True, "quiet_start": "00:00", "quiet_end": "23:59"})
    sent.clear()
    notifier.notify("replies", "t", "b", wait=True)
    assert not sent  # quiet hours
    notifier.notify("security", "t", "b", wait=True)
    assert sent  # security always gets through
    db.x("UPDATE devices SET push_sub=NULL")
    assert a


def test_quiet_hours_over_midnight():
    s = {"quiet_on": True, "quiet_start": "21:30", "quiet_end": "08:00"}
    assert notifier.in_quiet_hours(datetime(2026, 11, 17, 23, 0), s)
    assert notifier.in_quiet_hours(datetime(2026, 11, 17, 7, 59), s)
    assert not notifier.in_quiet_hours(datetime(2026, 11, 17, 12, 0), s)


# ---------------------------------------------------------------- notifier events
def test_events_job_reply_followup_digest(monkeypatch):
    calls = []
    monkeypatch.setattr(notifier, "notify", lambda cat, title, body, **kw: calls.append((cat, title, body, kw.get("url"))))
    db.set_setting("notify_state", {})
    db.set_setting("notify", {"quiet_on": False, "digest_on": True, "digest_time": "10:00"})
    now = datetime.now().replace(hour=10, minute=5, second=0, microsecond=0)
    notifier.tick(now)  # first run: baseline, no flood of old events
    calls.clear()
    st = db.get_setting("notify_state")
    st["digest_day"] = None
    db.set_setting("notify_state", st)
    start = (datetime.now() - timedelta(minutes=5)).strftime("%Y-%m-%d %H:%M:%S")
    lid = C.post("/api/leads", json={"name": "Agarwal Namkeen", "phone": "9811100044"}).get_json()["id"]
    jid = db.insert("jobs", {"type": "scrape", "params": json.dumps({"keywords": ["namkeen manufacturer"], "places": [{"label": "Indore"}]}),
                             "status": "done", "added": 7, "merged": 2, "started_at": start, "created_at": start,
                             "finished_at": (datetime.now() + timedelta(seconds=2)).strftime("%Y-%m-%d %H:%M:%S")})
    db.log_activity(lid, "reply", outcome="replied", subject="Re: Hing rates")
    due = (now - timedelta(seconds=30)).strftime("%Y-%m-%d %H:%M:%S")
    st = db.get_setting("notify_state")
    st["tasks_at"] = (now - timedelta(minutes=1)).strftime("%Y-%m-%d %H:%M:%S")
    db.set_setting("notify_state", st)
    db.insert("tasks", {"lead_id": lid, "title": "Call back", "type": "call", "due_at": due, "created_at": db.now()})
    notifier.tick(now)
    cats = [c[0] for c in calls]
    assert "jobs" in cats and "replies" in cats and "followups" in cats and "digest" in cats, calls
    job_call = next(c for c in calls if c[0] == "jobs")
    assert "7 new" in job_call[2] and job_call[3] == f"/m/#/job/{jid}"
    calls.clear()
    notifier.tick(now)
    assert not calls  # nothing repeats


def test_autopilot_runs_once_per_day(monkeypatch):
    monkeypatch.setattr(notifier, "notify", lambda *a, **k: None)
    tok = paired_token()
    h = cf(device=tok)
    params = {"sources": ["google_maps"], "keywords": ["hing wholesaler"], "places": [{"label": "Delhi", "city": "Delhi", "country": "India"}]}
    now = datetime(2026, 11, 16, 9, 30)  # a Monday
    r = C.post("/api/m/presets", json={"name": "Monday run", "params": params, "days": [0], "time": "09:00", "active": True}, headers=h)
    pid = r.get_json()["id"]
    assert [p["id"] for p in notifier.due_presets(now)] == [pid]
    before = db.q("SELECT count(*) n FROM jobs WHERE type='scrape' AND status='queued'", one=True)["n"]
    notifier._check_presets(now)
    notifier._check_presets(now)
    after = db.q("SELECT count(*) n FROM jobs WHERE type='scrape' AND status='queued'", one=True)["n"]
    assert after == before + 1
    assert not notifier.due_presets(datetime(2026, 11, 17, 9, 30))  # Tuesday
    db.x("UPDATE jobs SET status='cancelled' WHERE status='queued'")


def test_status_and_agenda_for_phone():
    tok = paired_token()
    s = C.get("/api/m/status", headers=cf(device=tok)).get_json()
    assert s["ok"] and s["device"]["name"] == "Test phone" and "counts" in s
    a = C.get("/api/m/agenda", headers=cf(device=tok)).get_json()
    assert a["ok"] and set(a) >= {"overdue", "today", "upcoming"}


def test_qr_decodes():
    cv2 = pytest.importorskip("cv2")
    import numpy as np
    text = "https://leads.hing.in/m/#pair=ABCD2345"
    m = qr.matrix(text)
    img = np.full(((len(m) + 8) * 8,) * 2, 255, np.uint8)
    for y, row in enumerate(m):
        for x, v in enumerate(row):
            if v:
                img[(y + 4) * 8:(y + 5) * 8, (x + 4) * 8:(x + 5) * 8] = 0
    assert cv2.QRCodeDetector().detectAndDecode(img)[0] == text
