"""The phone app: serves it (/m/) and the extra API it uses (/api/m/...). Laptop-only admin endpoints live under
/api/m/admin/ and are refused for anything that does not come from this laptop's own browser."""
import json
import os
import platform
import secrets
from datetime import datetime, timedelta

from flask import Blueprint, Response, g, jsonify, redirect, request, send_from_directory

from core import cloudflare, db, emailer, notifier, power, push, qr, remote
from core.library import SEGMENTS

VERSION = "4.2.4"
MOBILE_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "static", "m")
bp = Blueprint("mobile", __name__)
H = {}  # helpers handed over by app.py: lead_view, lead_filter


def ok(**kw):
    return jsonify({"ok": True, **kw})


def err(msg, code=400):
    return jsonify({"ok": False, "error": msg}), code


def register(app, **helpers):
    H.update(helpers)
    app.register_blueprint(bp)


def _local_only():
    if getattr(g, "remote", False):
        return err("Only on the laptop", 403)
    return None


# ====================================================================== the app's files
@bp.get("/m")
def m_root():
    return redirect("/m/")


@bp.get("/m/")
@bp.get("/m/share")
def m_index():
    r = send_from_directory(MOBILE_DIR, "index.html")
    r.headers["Cache-Control"] = "no-cache"
    return r


@bp.get("/m/<path:fn>")
def m_file(fn):
    if fn == "manifest.webmanifest":
        r = send_from_directory(MOBILE_DIR, fn, mimetype="application/manifest+json")
    else:
        r = send_from_directory(MOBILE_DIR, fn)
    if fn in ("sw.js", "app.js", "app.css", "manifest.webmanifest"):
        r.headers["Cache-Control"] = "no-cache"
    if fn == "sw.js":
        r.headers["Service-Worker-Allowed"] = "/m/"
    return r


# ====================================================================== pairing & this phone
@bp.get("/api/m/ping")
def ping():
    return ok(app="LeadDesk", version=VERSION)


@bp.post("/api/m/pair")
def pair():
    d = request.get_json(force=True, silent=True) or {}
    res, e = remote.pair(d.get("code"), d.get("name"), request.headers.get("User-Agent", ""))
    if e:
        return err(e, 400)
    return ok(**res)


def _me():
    dev = getattr(g, "device", None)
    if not dev:
        return None
    return db.q("SELECT * FROM devices WHERE id=?", (dev["id"],), one=True)


@bp.get("/api/m/me")
def me():
    d = _me()
    return ok(device=remote.device_public(d), categories=notifier.CATEGORIES, vapid=push.vapid_keys()["public"],
              local=not getattr(g, "remote", False), access_email=getattr(g, "access_email", None))


@bp.patch("/api/m/me")
def me_update():
    d = _me()
    if not d:
        return err("Pair this phone first")
    body = request.get_json(force=True) or {}
    upd = {}
    if body.get("name"):
        upd["name"] = str(body["name"]).strip()[:60]
    if isinstance(body.get("prefs"), dict):
        cur = json.loads(d.get("prefs") or "{}")
        cur.update({k: bool(v) for k, v in body["prefs"].items() if k in notifier.CATEGORIES})
        upd["prefs"] = json.dumps(cur)
    if upd:
        db.update("devices", d["id"], upd)
    return me()


@bp.post("/api/m/logout")
def logout():
    d = _me()
    if d:
        remote.revoke(d["id"])
    return ok()


@bp.post("/api/m/push")
def push_subscribe():
    d = _me()
    if not d:
        return err("Pair this phone first")
    sub = (request.get_json(force=True) or {}).get("subscription") or {}
    if not (isinstance(sub, dict) and str(sub.get("endpoint", "")).startswith("https://") and (sub.get("keys") or {}).get("p256dh")
            and (sub.get("keys") or {}).get("auth")):
        return err("Invalid push subscription")
    db.update("devices", d["id"], {"push_sub": json.dumps({"endpoint": sub["endpoint"], "keys": sub["keys"]})})
    return ok()


@bp.delete("/api/m/push")
def push_unsubscribe():
    d = _me()
    if d:
        db.update("devices", d["id"], {"push_sub": None})
    return ok()


@bp.post("/api/m/push/test")
def push_test():
    d = _me()
    if not d or not d.get("push_sub"):
        return err("Turn on notifications first")
    res = push.send_webpush(json.loads(d["push_sub"]), {"title": "🔔 LeadDesk test", "body": "Notifications work on this phone.",
                                                        "url": "/m/#/settings", "tag": "test"}, urgency="high")
    if res == "gone":
        db.update("devices", d["id"], {"push_sub": None})
        return err("This phone's notification permission expired — turn notifications on again.")
    return ok(result=res) if res == "ok" else err(f"Could not send: {res}")


# ====================================================================== home
def _running_job():
    j = db.q("SELECT id,type,params,status,progress,total,found,added,merged,message,started_at,created_at FROM jobs "
             "WHERE status IN ('running','paused') ORDER BY id LIMIT 1", one=True)
    if j:
        j["params"] = json.loads(j["params"] or "{}")
        j["summary"] = notifier.job_summary(j)
    return j


@bp.get("/api/m/status")
def status():
    es = emailer.email_settings()
    p = emailer.profile()
    return ok(
        version=VERSION, time=db.now(), laptop=platform.node() or "Laptop",
        power={"keep_awake": power.settings()["keep_awake"], "battery": power.battery(), **power.autostart_status()},
        job=_running_job(), queued=db.q("SELECT count(*) n FROM jobs WHERE status='queued'", one=True)["n"],
        email={"configured": bool(es.get("username")), "enabled": bool(es.get("sending_enabled")),
               "sent_today": emailer.sent_today(), "limit": emailer.effective_limit(es),
               "alert": (db.get_setting("email_alert") or {}).get("msg"),
               "active": db.q("SELECT count(*) n FROM enrollments WHERE status='active'", one=True)["n"]},
        counts=notifier.digest_counts(), browser_ok=(db.get_setting("browser_test") or {}).get("ok"),
        profile={"company": p.get("company"), "sender_name": p.get("sender_name")},
        device=remote.device_public(_me()), remote_mode=remote.config()["mode"], remote_login=remote.config().get("login"),
        total_leads=db.q("SELECT count(*) n FROM leads WHERE do_not_contact=0", one=True)["n"],
    )


@bp.post("/api/m/email_sending")
def email_sending():
    on = bool((request.get_json(force=True) or {}).get("on"))
    es = emailer.email_settings()
    if on and not es.get("username"):
        return err("Connect your mailbox on the laptop first (Settings → Email).")
    cur = db.get_setting("email", {}) or {}
    cur["sending_enabled"] = on
    db.set_setting("email", cur)
    if on:
        emailer.set_alert(None)
    return ok(enabled=on)


# ====================================================================== search options & presets
CITY_GROUPS = [
    {"key": "ncr", "label": "Delhi NCR", "market": "india", "names": ["Delhi", "Noida", "Ghaziabad", "Gurugram", "Faridabad"]},
    {"key": "hubs", "label": "Spice & namkeen hubs", "market": "india",
     "names": ["Hathras", "Bikaner", "Ratlam", "Indore", "Rajkot", "Unjha", "Ahmedabad", "Jaipur", "Kochi"]},
    {"key": "mandis", "label": "Wholesale markets", "market": "india", "areas": True},
    {"key": "gulf", "label": "Gulf", "market": "global",
     "countries": ["United Arab Emirates", "Saudi Arabia", "Qatar", "Oman", "Kuwait", "Bahrain"]},
    {"key": "uk", "label": "UK", "market": "global", "countries": ["United Kingdom"]},
    {"key": "na", "label": "USA + Canada", "market": "global", "countries": ["United States", "Canada"]},
    {"key": "sea", "label": "SE Asia + Oz", "market": "global", "countries": ["Singapore", "Malaysia", "Australia", "New Zealand"]},
    {"key": "africa", "label": "Africa", "market": "global", "countries": ["South Africa", "Kenya", "Tanzania", "Uganda", "Mauritius"]},
]


def _preset_view(p):
    p = dict(p)
    p["params"] = json.loads(p["params"] or "{}")
    p["days"] = [int(x) for x in str(p.get("days") or "").split(",") if x.strip().isdigit()]
    return p


@bp.get("/api/m/search_options")
def search_options():
    st = db.get_setting("scraper", {}) or {}
    recent = []
    for j in db.q("SELECT id, params, created_at, added FROM jobs WHERE type='scrape' ORDER BY id DESC LIMIT 6"):
        pr = json.loads(j["params"] or "{}")
        recent.append({"id": j["id"], "params": pr, "summary": notifier.job_summary({"type": "scrape", "params": pr}),
                       "at": j["created_at"], "added": j["added"]})
    return ok(
        keywords=db.q("SELECT id, keyword, segment, priority, market, last_run_at FROM keywords WHERE active=1 ORDER BY priority, segment, keyword"),
        cities=db.q("SELECT id, name, city, region, country, tier FROM cities WHERE active=1 ORDER BY country='India' DESC, tier, name"),
        segments=[{"key": k, "label": v.get("label", k)} for k, v in SEGMENTS.items()],
        city_groups=CITY_GROUPS, presets=[_preset_view(p) for p in db.q("SELECT * FROM presets ORDER BY name")],
        recent=recent,
        defaults={"crosscheck_indiamart": st.get("crosscheck_indiamart", True) is not False,
                  "crosscheck_justdial": bool(st.get("crosscheck_justdial")), "crosscheck_max": st.get("crosscheck_max") or 40},
    )


def _clean_params(p):
    p = p or {}
    if not p.get("keywords") or not (p.get("places") or p.get("cities")):
        raise ValueError("Pick at least one keyword and one city")
    return {k: p[k] for k in ("sources", "keywords", "places", "limit", "skip_recent_days", "enrich", "market", "crosscheck", "until_dry")
            if k in p}


def _schedule_fields(d):
    out = {}
    if "days" in d:
        out["days"] = ",".join(str(int(x)) for x in d.get("days") or [] if str(x).isdigit() and 0 <= int(x) <= 6)
    if "time" in d:
        t = str(d.get("time") or "").strip()
        out["time"] = t if len(t) == 5 and t[2] == ":" else ""
    if "active" in d:
        out["active"] = 1 if d.get("active") else 0
    return out


@bp.get("/api/m/presets")
def presets():
    return ok(rows=[_preset_view(p) for p in db.q("SELECT * FROM presets ORDER BY name")])


@bp.post("/api/m/presets")
def preset_create():
    d = request.get_json(force=True) or {}
    try:
        params = _clean_params(d.get("params"))
    except ValueError as e:
        return err(str(e))
    rec = {"name": (d.get("name") or "My search").strip()[:80], "params": json.dumps(params), "created_at": db.now(),
           **_schedule_fields(d)}
    return ok(id=db.insert("presets", rec))


@bp.patch("/api/m/presets/<int:pid>")
def preset_update(pid):
    d = request.get_json(force=True) or {}
    upd = _schedule_fields(d)
    if d.get("name"):
        upd["name"] = d["name"].strip()[:80]
    if d.get("params"):
        try:
            upd["params"] = json.dumps(_clean_params(d["params"]))
        except ValueError as e:
            return err(str(e))
    db.update("presets", pid, upd)
    return ok()


@bp.delete("/api/m/presets/<int:pid>")
def preset_delete(pid):
    db.x("DELETE FROM presets WHERE id=?", (pid,))
    return ok()


@bp.post("/api/m/presets/<int:pid>/run")
def preset_run(pid):
    p = db.q("SELECT * FROM presets WHERE id=?", (pid,), one=True)
    if not p:
        return err("Not found", 404)
    return ok(job_id=notifier.run_preset(p, by="phone"))


# ====================================================================== jobs & agenda
@bp.get("/api/m/job/<int:jid>")
def job_detail(jid):
    j = db.q("SELECT * FROM jobs WHERE id=?", (jid,), one=True)
    if not j:
        return err("Not found", 404)
    j["params"] = json.loads(j["params"] or "{}")
    j["summary"] = notifier.job_summary(j)
    j["log"] = "\n".join((j.get("log") or "").split("\n")[-80:])
    ids = [r["id"] for r in notifier.job_new_leads(j)][:60] if j["type"] == "scrape" else []
    leads = [H["lead_view"](r) for r in db.q(f"SELECT * FROM leads WHERE id IN ({','.join('?' * len(ids)) or '0'}) "
                                             "ORDER BY score DESC", ids)] if ids else []
    for l in leads:
        l.pop("site_text", None)
    return ok(job=j, leads=leads)


@bp.get("/api/m/agenda")
def agenda():
    now = datetime.now()
    start, end = now.strftime("%Y-%m-%d 00:00:00"), now.strftime("%Y-%m-%d 23:59:59")
    week = (now + timedelta(days=7)).strftime("%Y-%m-%d 23:59:59")
    from core.utils import display_phone, wa_link
    rows = db.q("""SELECT t.*, l.name lead_name, l.phone, l.phone_type, l.whatsapp, l.city, l.grade, l.score, l.stage, l.segment
                   FROM tasks t LEFT JOIN leads l ON l.id=t.lead_id
                   WHERE t.done=0 AND t.due_at<=? AND coalesce(l.do_not_contact,0)=0 ORDER BY t.due_at LIMIT 400""", (week,))
    out = {"overdue": [], "today": [], "upcoming": []}
    for r in rows:
        r["phone_display"] = display_phone(r.get("phone"))
        r["wa"] = wa_link(r.get("whatsapp") or (r.get("phone") if r.get("phone_type") in ("mobile", "phone") else None))
        k = "overdue" if r["due_at"] < start else "today" if r["due_at"] <= end else "upcoming"
        out[k].append(r)
    done_today = db.q("SELECT count(*) n FROM tasks WHERE done=1 AND done_at>=?", (start,), one=True)["n"]
    return ok(done_today=done_today, **out)


# ====================================================================== laptop-only admin (Settings → Phone app)
@bp.get("/api/m/admin")
def admin():
    if (r := _local_only()):
        return r
    devices = [remote.device_public(d) | {"user_agent": d.get("user_agent")} for d in
               db.q("SELECT * FROM devices ORDER BY revoked_at IS NOT NULL, last_seen_at DESC LIMIT 30")]
    log = db.q("""SELECT r.*, d.name device FROM remote_log r LEFT JOIN devices d ON d.id=r.device_id
                  ORDER BY r.id DESC LIMIT 150""")
    day_ago = (datetime.now() - timedelta(days=1)).strftime("%Y-%m-%d %H:%M:%S")
    blocked_24h = db.q("SELECT count(*) n FROM remote_log WHERE status IN (401,403,429) AND at>=?", (day_ago,), one=True)["n"]
    try:
        import jwt  # noqa: F401
        jwt_ok = True
    except ImportError:
        jwt_ok = False
    return ok(remote=remote.config(), devices=devices, log=log, blocked_24h=blocked_24h, pairing=remote.pairing_active(),
              notify=notifier.settings(), categories=notifier.CATEGORIES, power=power.settings(),
              autostart=power.autostart_status(), battery=power.battery(), version=VERSION, jwt_ok=jwt_ok,
              port=int(os.environ.get("LEADDESK_PORT", 5577)), remote_port=remote.remote_port(), platform=platform.system(),
              cf=cloudflare.status(), cf_progress=cloudflare.progress())


@bp.post("/api/m/admin/remote")
def admin_remote():
    if (r := _local_only()):
        return r
    d = request.get_json(force=True) or {}
    cur = remote.config()
    for k in ("mode", "public_url", "cf_team", "cf_aud", "ts_user", "via"):
        if k in d:
            cur[k] = (d[k] or "").strip()
    cur["public_url"] = remote.normalize_url(cur["public_url"])
    cur["cf_team"] = remote.normalize_team(cur["cf_team"])
    if cur["mode"] == "off" and remote.config().get("via") == "workers":
        cloudflare.stop_connector()
    if cur["mode"] not in ("off", "cloudflare", "tailscale"):
        return err("Unknown mode")
    if cur["mode"] == "cloudflare" and cur.get("login") != "key" and not (cur["cf_team"] and cur["cf_aud"]):
        return err("Enter your Cloudflare team name and the Application Audience (AUD) tag before switching on.")
    if cur["mode"] != "off" and not cur["public_url"].startswith("https://"):
        return err("Enter the public address of LeadDesk (starting with https://).")
    db.set_setting("remote", cur)
    return ok(remote=cur)


@bp.post("/api/m/admin/pair")
def admin_pair():
    if (r := _local_only()):
        return r
    code, ttl = remote.start_pairing()
    base = remote.config()["public_url"]
    url = f"{base}/m/#pair={code}" if base else None
    return ok(code=code, expires_in=ttl, url=url, qr=qr.svg(url, scale=5) if url else None)


@bp.post("/api/m/admin/pair/cancel")
def admin_pair_cancel():
    if (r := _local_only()):
        return r
    remote.cancel_pairing()
    return ok()


@bp.post("/api/m/admin/devices/<int:did>/revoke")
def admin_revoke(did):
    if (r := _local_only()):
        return r
    remote.revoke(did)
    return ok()


@bp.post("/api/m/admin/devices/revoke_all")
def admin_revoke_all():
    if (r := _local_only()):
        return r
    remote.revoke_all()
    return ok()


@bp.patch("/api/m/admin/devices/<int:did>")
def admin_rename(did):
    if (r := _local_only()):
        return r
    name = ((request.get_json(force=True) or {}).get("name") or "").strip()[:60]
    if name:
        db.update("devices", did, {"name": name})
    return ok()


@bp.post("/api/m/admin/selfcheck")
def admin_selfcheck():
    if (r := _local_only()):
        return r
    return ok(**remote.self_check())


@bp.post("/api/m/admin/notify")
def admin_notify():
    if (r := _local_only()):
        return r
    d = request.get_json(force=True) or {}
    cur = notifier.settings()
    for k in ("quiet_on", "digest_on", "ntfy_on"):
        if k in d:
            cur[k] = bool(d[k])
    for k in ("quiet_start", "quiet_end", "digest_time", "ntfy_server", "ntfy_topic"):
        if k in d:
            cur[k] = str(d[k] or "").strip()
    if cur.get("ntfy_on") and not cur.get("ntfy_topic"):
        cur["ntfy_topic"] = "leaddesk-" + secrets.token_urlsafe(16).replace("_", "").replace("-", "")[:20].lower()
    db.set_setting("notify", cur)
    return ok(notify=cur)


@bp.post("/api/m/admin/test_push")
def admin_test_push():
    if (r := _local_only()):
        return r
    n = notifier.notify("security", "🔔 Test from your laptop", "LeadDesk can reach this phone.", url="/m/#/home",
                        tag="test", generic="Test from your laptop", wait=True)
    return ok(sent=n or 0)


@bp.post("/api/m/admin/power")
def admin_power():
    if (r := _local_only()):
        return r
    d = request.get_json(force=True) or {}
    cur = power.settings()
    if d.get("keep_awake") in ("off", "jobs", "always"):
        cur["keep_awake"] = d["keep_awake"]
    db.set_setting("power", cur)
    res = {}
    if "autostart" in d:
        res = power.set_autostart(bool(d["autostart"]))
        if res.get("error"):
            return err(res["error"])
    return ok(power=cur, autostart=power.autostart_status())


@bp.get("/api/m/admin/qr.svg")
def admin_qr():
    if (r := _local_only()):
        return r
    text = request.args.get("t", "")[:500]
    return Response(qr.svg(text, scale=5), mimetype="image/svg+xml")


# ---------------------------------------------------------------- one-click Cloudflare (no domain)
@bp.get("/api/m/admin/cf")
def admin_cf():
    if (r := _local_only()):
        return r
    return ok(status=cloudflare.status(), progress=cloudflare.progress())


@bp.post("/api/m/admin/cf/setup")
def admin_cf_setup():
    if (r := _local_only()):
        return r
    d = request.get_json(force=True) or {}
    try:
        cloudflare.start_setup(d.get("token"), d.get("email"), d.get("account_id"), login=d.get("login") or "key")
    except ValueError as e:
        return err(str(e))
    return ok()


@bp.post("/api/m/admin/cf/restart")
def admin_cf_restart():
    if (r := _local_only()):
        return r
    try:
        if not cloudflare.start_connector():
            return err("Set up phone access first.")
    except Exception as e:
        return err(f"Could not start the connector: {e}")
    return ok(connected=cloudflare.wait_connected(30))


@bp.post("/api/m/admin/cf/disconnect")
def admin_cf_disconnect():
    if (r := _local_only()):
        return r
    cloudflare.disconnect()
    return ok()
