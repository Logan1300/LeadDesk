"""Secure remote access for the LeadDesk phone app.

LeadDesk itself only ever listens on 127.0.0.1 (this laptop). The phone reaches it through a tunnel that the laptop
opens *outwards* (Cloudflare Tunnel — recommended — or Tailscale), so no port is ever opened on your router.

Every request that did not come from this laptop's own browser must pass ALL of these checks:
  1. Remote access is switched on (Settings → Phone app). Off = everything from outside is refused.
  2. Cloudflare mode: a valid Cloudflare Access login token (signed by Cloudflare for YOUR team and YOUR app, checked
     here with Cloudflare's public keys). Tailscale mode: the request must come through Tailscale (optionally from
     your Tailscale login only).
  3. A device key: each phone is paired once by scanning a QR code on the laptop and gets its own 256-bit key.
     Only a hash of the key is stored here; any phone can be signed out instantly.
  4. An allow-list: the phone can only use the screens it needs. Backup, restore, settings, deleting leads,
     importing files and the desktop pages are never reachable from outside.
Failed attempts are rate-limited, every remote request is written to an access log, and new phones trigger an alert.

Requests from this laptop's own browser are also hardened: requests sent by *other* websites (CSRF / DNS-rebinding)
are refused."""
import hashlib
import json
import os
import re
import secrets
import threading
import time
from datetime import datetime, timedelta

from flask import g, jsonify, make_response, request

from . import db

FORWARD_HEADERS = ("Cf-Ray", "Cf-Connecting-Ip", "Cf-Access-Jwt-Assertion", "X-Forwarded-For", "X-Forwarded-Host",
                   "X-Real-Ip", "Forwarded", "Tailscale-User-Login", "Tailscale-User-Name", "X-Leaddesk-Access-Jwt",
                   "X-Leaddesk-Client-Ip")


def remote_port():
    """Phone traffic arrives on its own port (5578 by default). Anything on that port is ALWAYS treated as remote,
    whatever its headers say — so a tunnel can never be mistaken for this laptop's own browser."""
    return int(os.environ.get("LEADDESK_REMOTE_PORT") or int(os.environ.get("LEADDESK_PORT", 5577)) + 1)
LOCAL_HOSTS = {"localhost", "127.0.0.1", "[::1]", "::1"}
PAIR_ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"  # no 0/O, 1/I
PAIR_TTL = 10 * 60
PAIR_MAX_TRIES = 5
FAIL_LIMIT, FAIL_WINDOW, BLOCK_FOR = 12, 10 * 60, 30 * 60

_lock = threading.Lock()
_pairing = {}  # {"hash", "expires", "tries", "code"}
_fails = {}  # ip -> [timestamps]
_blocked = {}  # ip -> until
_jwks = {}  # team -> PyJWKClient
_seen_write = {}  # device id -> last time last_seen was written

DEFAULTS = {"mode": "off", "public_url": "", "cf_team": "", "cf_aud": "", "ts_user": ""}


def config():
    c = dict(DEFAULTS)
    c.update(db.get_setting("remote", {}) or {})
    return c


def normalize_team(t):
    t = (t or "").strip().lower()
    t = re.sub(r"^https?://", "", t).split("/")[0]
    return t.replace(".cloudflareaccess.com", "")


def normalize_url(u):
    u = (u or "").strip().rstrip("/")
    if u and not re.match(r"^https?://", u):
        u = "https://" + u
    return u


# ------------------------------------------------------------------ who is calling?
def _host():
    h = (request.headers.get("Host") or "").lower()
    if h.startswith("["):
        return h.split("]")[0] + "]"
    return h.split(":")[0]


def is_local():
    """True only for this laptop's own browser talking straight to LeadDesk (not through any tunnel/proxy)."""
    if str(request.environ.get("SERVER_PORT")) == str(remote_port()):
        return False
    if request.remote_addr not in ("127.0.0.1", "::1"):
        return False
    if _host() not in LOCAL_HOSTS:
        return False
    return not any(request.headers.get(h) for h in FORWARD_HEADERS)


def on_phone_port():
    """The phone-only port (127.0.0.1:5578) is reachable only by cloudflared, i.e. only through your own Worker."""
    return str(request.environ.get("SERVER_PORT")) == str(remote_port())


def client_ip():
    if not on_phone_port():  # headers set by our Worker are trusted only where only our Worker can reach
        return (request.headers.get("Cf-Connecting-Ip") or (request.headers.get("X-Forwarded-For") or "").split(",")[0].strip()
                or request.remote_addr or "?")
    return (request.headers.get("X-Leaddesk-Client-Ip") or request.headers.get("Cf-Connecting-Ip")
            or (request.headers.get("X-Forwarded-For") or "").split(",")[0].strip() or request.remote_addr or "?")


def client_country():
    return (request.headers.get("X-Leaddesk-Country") if on_phone_port() else None) or request.headers.get("Cf-Ipcountry") or ""


# ------------------------------------------------------------------ rate limiting
def _blocked_ip(ip):
    with _lock:
        until = _blocked.get(ip)
        if until and until > time.time():
            return True
        _blocked.pop(ip, None)
        return False


def _fail(ip, why):
    with _lock:
        now = time.time()
        lst = [t for t in _fails.get(ip, []) if t > now - FAIL_WINDOW] + [now]
        _fails[ip] = lst
        block = len(lst) >= FAIL_LIMIT
        if block:
            _blocked[ip] = now + BLOCK_FOR
            _fails.pop(ip, None)
    log(None, 401, why)
    if block:
        from . import notifier
        notifier.security_alert("Too many failed attempts",
                                f"Blocked {ip}{' (' + client_country() + ')' if client_country() else ''} for 30 minutes.")


# ------------------------------------------------------------------ Cloudflare Access token
def verify_cf_access(token, team, aud):
    """Checks signature (Cloudflare's rotating public keys for your team), audience (your app), issuer and expiry.
    → claims dict, or raises."""
    import jwt
    if not (token and team and aud):
        raise ValueError("Cloudflare Access is not set up")
    client = _jwks.get(team)
    if client is None:
        client = jwt.PyJWKClient(f"https://{team}.cloudflareaccess.com/cdn-cgi/access/certs", cache_keys=True,
                                 lifespan=3600, timeout=10)
        _jwks[team] = client
    key = client.get_signing_key_from_jwt(token).key
    return jwt.decode(token, key, algorithms=["RS256"], audience=aud, issuer=f"https://{team}.cloudflareaccess.com",
                      leeway=60, options={"require": ["exp", "iat", "aud", "iss"]})


# ------------------------------------------------------------------ devices & pairing
def _hash(token):
    return hashlib.sha256(token.encode()).hexdigest()


def start_pairing():
    code = "".join(secrets.choice(PAIR_ALPHABET) for _ in range(8))
    with _lock:
        _pairing.clear()
        _pairing.update({"hash": _hash(code), "expires": time.time() + PAIR_TTL, "tries": 0})
    return code, PAIR_TTL


def cancel_pairing():
    with _lock:
        _pairing.clear()


def pairing_active():
    with _lock:
        return bool(_pairing) and _pairing["expires"] > time.time()


def pair(code, name, user_agent=""):
    code = re.sub(r"[^A-Z0-9]", "", (code or "").upper())
    with _lock:
        if not _pairing or _pairing["expires"] < time.time():
            _pairing.clear()
            return None, "No pairing code is active. On the laptop open Settings → Phone app → Pair a phone."
        _pairing["tries"] += 1
        if not secrets.compare_digest(_hash(code), _pairing["hash"]):
            if _pairing["tries"] >= PAIR_MAX_TRIES:
                _pairing.clear()
                return None, "Wrong code too many times — start pairing again on the laptop."
            return None, "That code is not right. Check the 8 characters shown on the laptop."
        _pairing.clear()
    token = "ld_" + secrets.token_urlsafe(32)
    name = (name or "").strip()[:60] or _guess_name(user_agent)
    did = db.insert("devices", {"name": name, "token_hash": _hash(token), "created_at": db.now(), "last_seen_at": db.now(),
                                "last_ip": client_ip(), "last_country": client_country(), "user_agent": user_agent[:300],
                                "prefs": "{}"})
    from . import notifier
    notifier.security_alert("New phone paired", f"“{name}” can now use LeadDesk. Not you? Sign it out on the laptop.",
                            exclude=did)
    return {"token": token, "device": device_public(db.q("SELECT * FROM devices WHERE id=?", (did,), one=True))}, None


def _guess_name(ua):
    ua = ua or ""
    for pat, nm in ((r"iPhone", "iPhone"), (r"iPad", "iPad"), (r"SM-[A-Z0-9]+", None), (r"Pixel [0-9a-zA-Z ]+", None),
                    (r"Android", "Android phone")):
        m = re.search(pat, ua)
        if m:
            return nm or m.group(0).strip()
    return "Phone"


def device_by_token(token):
    if not token or not token.startswith("ld_"):
        return None
    return db.q("SELECT * FROM devices WHERE token_hash=? AND revoked_at IS NULL", (_hash(token),), one=True)


def device_public(d):
    if not d:
        return None
    try:
        prefs = json.loads(d.get("prefs") or "{}")
    except Exception:
        prefs = {}
    return {"id": d["id"], "name": d["name"], "created_at": d["created_at"], "last_seen_at": d["last_seen_at"],
            "last_ip": d.get("last_ip"), "last_country": d.get("last_country"), "push": bool(d.get("push_sub")),
            "prefs": prefs, "revoked_at": d.get("revoked_at")}


def revoke(device_id):
    db.x("UPDATE devices SET revoked_at=?, push_sub=NULL WHERE id=? AND revoked_at IS NULL", (db.now(), device_id))


def revoke_all():
    db.x("UPDATE devices SET revoked_at=?, push_sub=NULL WHERE revoked_at IS NULL", (db.now(),))


# ------------------------------------------------------------------ what the phone may use
_ID = r"\d+"
ALLOW = [
    ("GET", r"/api/(meta|dashboard|leads|tasks|jobs|keywords|cities|templates|call_queue|pipeline|export|sequences|email/replies|sessions)"),
    ("GET", rf"/api/leads/{_ID}(/render)?"),
    ("GET", rf"/api/(jobs|call_script)/{_ID}"),
    ("POST", r"/api/(leads|tasks|jobs|keywords|cities|import/paste|leads/bulk)"),
    ("POST", rf"/api/leads/{_ID}/(activity|email|enrich)"),
    ("POST", rf"/api/jobs/{_ID}/(cancel|resume)"),
    ("PATCH", rf"/api/(leads|tasks)/{_ID}"),
    ("DELETE", rf"/api/tasks/{_ID}"),
    ("GET|POST|PATCH|DELETE", r"/api/m/(?!admin).*"),
]
BULK_ALLOWED = {"stage", "tag", "untag", "star", "enroll", "enrich", "crosscheck", "rescore", "segment"}
PUBLIC_PATHS = re.compile(r"^/(m/?|m/(index\.html|share|app\.js|app\.css|sw\.js|manifest\.webmanifest|icons/[\w.-]+))$")


def allowed(method, path):
    for m, pat in ALLOW:
        if method in m.split("|") and re.fullmatch(pat, path):
            return True
    return False


# ------------------------------------------------------------------ the gate (runs before every request)
def deny(status, msg, code="blocked"):
    r = jsonify({"ok": False, "error": msg, "ld": code})
    r.status_code = status
    return r


def gate():
    g.remote, g.device, g.access_email = False, None, None
    if is_local():
        auth = request.headers.get("Authorization") or ""
        if auth.lower().startswith("bearer "):
            g.device = device_by_token(auth[7:].strip())
        if request.method not in ("GET", "HEAD", "OPTIONS") and not request.path.startswith("/api/capture"):
            # refuse writes that another website tries to send to LeadDesk through your browser
            origin = request.headers.get("Origin")
            site = request.headers.get("Sec-Fetch-Site")
            if site == "cross-site" or (origin and origin != "null" and re.sub(r"^https?://", "", origin).split(":")[0] not in LOCAL_HOSTS):
                return deny(403, "Blocked a request from another website.")
        return None

    g.remote = True
    path = request.path
    ip = client_ip()
    cfg = config()
    if _blocked_ip(ip):
        return deny(429, "Too many failed attempts from this network. Try again in 30 minutes.")
    if cfg["mode"] not in ("cloudflare", "tailscale"):
        log(None, 403, "remote access off")
        return deny(403, "Remote access is switched off on the laptop (LeadDesk → Settings → Phone app).", "off")

    # layer 2: the tunnel's own login
    if cfg["mode"] == "cloudflare" and cfg.get("via") == "workers" and cfg.get("login") == "key":
        # no Zero Trust (no card): only requests that came through YOUR Worker → tunnel → phone-only port get in, and
        # every data request still needs a paired phone's key below. The Worker already turned away key-less requests.
        if not on_phone_port():
            _fail(ip, "not via the phone gateway")
            return deny(403, "Phones reach LeadDesk only through its own workers.dev address.", "no_access")
    elif cfg["mode"] == "cloudflare":
        tok = request.headers.get("Cf-Access-Jwt-Assertion") or request.headers.get("X-Leaddesk-Access-Jwt")
        if not tok:
            _fail(ip, "no Cloudflare Access login")
            return deny(403, "This address must be opened through Cloudflare Access.", "no_access")
        try:
            claims = verify_cf_access(tok, normalize_team(cfg["cf_team"]), cfg["cf_aud"].strip())
            g.access_email = claims.get("email") or claims.get("common_name")
        except ImportError:
            return deny(503, "LeadDesk needs an update to check Cloudflare logins: close it and run start.bat again.")
        except Exception as e:
            _fail(ip, f"bad Cloudflare Access token: {str(e)[:80]}")
            return deny(403, "Your Cloudflare login could not be verified. Close the app and open it again to sign in.",
                        "access_invalid")
    else:  # tailscale
        login = request.headers.get("Tailscale-User-Login") or ""
        if not login and not request.headers.get("X-Forwarded-For"):
            _fail(ip, "not via Tailscale")
            return deny(403, "This address must be opened through Tailscale.")
        want = (cfg.get("ts_user") or "").strip().lower()
        if want and login.lower() != want:
            _fail(ip, f"Tailscale user {login or '?'} not allowed")
            return deny(403, "Your Tailscale account is not allowed to use this LeadDesk.")
        g.access_email = login or None

    # the phone app's own files carry no data
    if request.method == "GET" and PUBLIC_PATHS.match(path):
        return None
    if path == "/" and request.method == "GET":
        r = make_response("", 302)
        r.headers["Location"] = "/m/"
        return r
    if path == "/api/m/pair" and request.method == "POST":
        return None
    if path == "/api/m/ping":
        return None

    # layer 3: device key
    auth = request.headers.get("Authorization") or ""
    dev = device_by_token(auth[7:].strip() if auth.lower().startswith("bearer ") else "")
    if not dev:
        _fail(ip, "missing or wrong device key")
        return deny(401, "This phone is not paired (or was signed out). Pair it again from the laptop.", "unpaired")
    g.device = dev
    now = time.time()
    if now - _seen_write.get(dev["id"], 0) > 60:
        _seen_write[dev["id"]] = now
        db.x("UPDATE devices SET last_seen_at=?, last_ip=?, last_country=? WHERE id=?",
             (db.now(), ip, client_country(), dev["id"]))

    # layer 4: allow-list
    if not allowed(request.method, path):
        log(dev["id"], 403, "not allowed from phone")
        return deny(403, "That is only available on the laptop.", "laptop_only")
    if path == "/api/leads/bulk":
        body = request.get_json(silent=True) or {}
        if body.get("action") not in BULK_ALLOWED or body.get("all_matching"):
            log(dev["id"], 403, f"bulk {body.get('action')} not allowed")
            return deny(403, "That bulk action is only available on the laptop.", "laptop_only")

    # offline queue replays: the same request id is only ever applied once
    rid = request.headers.get("X-Request-Id")
    if rid and request.method in ("POST", "PATCH", "DELETE"):
        prev = db.q("SELECT status, body FROM remote_requests WHERE rid=? AND device_id=?", (rid[:80], dev["id"]), one=True)
        if prev:
            r = make_response(prev["body"], prev["status"])
            r.headers["Content-Type"] = "application/json"
            r.headers["X-Replayed"] = "1"
            return r
    return None


def after(resp):
    if getattr(g, "remote", False):
        path = request.path
        dev = getattr(g, "device", None)
        if path.startswith("/api/") and path != "/api/m/ping":
            log(dev["id"] if dev else None, resp.status_code)
        rid = request.headers.get("X-Request-Id")
        if dev and rid and request.method in ("POST", "PATCH", "DELETE") and resp.status_code < 500 \
                and resp.mimetype == "application/json" and not resp.headers.get("X-Replayed"):
            try:
                db.x("INSERT OR IGNORE INTO remote_requests(rid, device_id, at, status, body) VALUES(?,?,?,?,?)",
                     (rid[:80], dev["id"], db.now(), resp.status_code, resp.get_data(as_text=True)[:200000]))
            except Exception:
                pass
        resp.headers["Cache-Control"] = resp.headers.get("Cache-Control") or "no-store"
    # security headers everywhere
    resp.headers.setdefault("X-Content-Type-Options", "nosniff")
    resp.headers.setdefault("Referrer-Policy", "no-referrer")
    if not request.path.startswith("/capture"):
        resp.headers.setdefault("X-Frame-Options", "DENY")
    if request.path.startswith("/m"):
        resp.headers.setdefault("Content-Security-Policy",
                                "default-src 'self'; img-src 'self' data: blob:; style-src 'self' 'unsafe-inline'; "
                                "script-src 'self'; connect-src 'self'; frame-ancestors 'none'; base-uri 'none'; "
                                "form-action 'self'; manifest-src 'self'; worker-src 'self'")
        resp.headers.setdefault("Permissions-Policy", "camera=(), microphone=(self), geolocation=()")
    return resp


# ------------------------------------------------------------------ access log
def log(device_id, status, note=None):
    try:
        db.x("INSERT INTO remote_log(at, device_id, ip, country, method, path, status, note, who) VALUES(?,?,?,?,?,?,?,?,?)",
             (db.now(), device_id, client_ip(), client_country(), request.method, request.path[:200], status, note,
              getattr(g, "access_email", None)))
    except Exception:
        pass


def prune():
    old = (datetime.now() - timedelta(days=60)).strftime("%Y-%m-%d %H:%M:%S")
    db.x("DELETE FROM remote_log WHERE at<?", (old,))
    db.x("DELETE FROM remote_requests WHERE at<?", ((datetime.now() - timedelta(days=14)).strftime("%Y-%m-%d %H:%M:%S"),))


# ------------------------------------------------------------------ self-check from the laptop
def self_check():
    """Opens your public address from the laptop, the way a stranger would, and reports what protects it."""
    import requests
    cfg = config()
    url = normalize_url(cfg["public_url"])
    out = {"url": url, "mode": cfg["mode"], "checks": []}
    add = lambda ok, text: out["checks"].append({"ok": ok, "text": text})  # noqa: E731
    if cfg["mode"] == "off":
        add(None, "Remote access is switched off — nothing from outside can reach LeadDesk.")
        return out
    if not url:
        add(False, "Enter your public address (e.g. https://leads.yourbusiness.in) first.")
        return out
    if not url.startswith("https://"):
        add(False, "The address must start with https://")
    keymode = cfg["mode"] == "cloudflare" and cfg.get("login") == "key"
    if cfg["mode"] == "cloudflare" and not keymode:
        add(bool(cfg["cf_team"] and cfg["cf_aud"]), "Cloudflare team name and Application Audience (AUD) tag entered"
            if cfg["cf_team"] and cfg["cf_aud"] else "Enter your Cloudflare team name and AUD tag (step 4).")
        try:
            import jwt  # noqa: F401
            add(True, "Login-token checker installed")
        except ImportError:
            add(False, "Login-token checker missing — close LeadDesk and run start.bat again to install updates.")
    try:
        r = requests.get(url + "/api/m/ping", allow_redirects=False, timeout=15)
    except Exception as e:
        add(False, f"Could not open {url} — check the address, or that the tunnel is installed and running. ({str(e)[:90]})")
        return out
    loc = r.headers.get("Location", "")
    if keymode:
        if r.status_code == 200 and "LeadDesk" in r.text:
            add(True, "Tunnel is running: your phone can reach this laptop")
            try:
                r2 = requests.get(url + "/api/leads", allow_redirects=False, timeout=15)
                r3 = requests.get(url + "/api/leads", headers={"Authorization": "Bearer ld_" + secrets.token_urlsafe(32)},
                                  allow_redirects=False, timeout=15)
                if r2.status_code == 401 and r3.status_code == 401:
                    add(True, "Your leads are locked: a stranger without a paired phone's key gets nothing")
                else:
                    add(False, f"Leads answered HTTP {r2.status_code}/{r3.status_code} to a stranger — press “Set up again”.")
            except Exception as e:
                add(False, f"Could not finish the check ({str(e)[:80]})")
        elif r.status_code >= 500 or "laptop_offline" in r.text:
            add(False, "Cloudflare answered but could not reach this laptop. Press “Restart connector” and check again.")
        else:
            add(False, f"Unexpected answer from {url}: HTTP {r.status_code}. A brand-new address can take a few minutes.")
        return out
    if r.status_code in (301, 302, 303, 307, 308) and "cloudflareaccess.com" in loc:
        team = re.search(r"https://([\w-]+)\.cloudflareaccess\.com", loc)
        add(True, "Tunnel is running and strangers are stopped by the Cloudflare Access login page")
        if team and cfg["cf_team"] and team.group(1) != normalize_team(cfg["cf_team"]):
            add(False, f"The login page belongs to team “{team.group(1)}”, but you entered “{normalize_team(cfg['cf_team'])}”.")
    elif r.status_code >= 500:
        port = os.environ.get("LEADDESK_PORT", "5577")
        add(False, f"Cloudflare answered but could not reach this laptop (HTTP {r.status_code}). Is the tunnel service running, "
                   f"and is its route pointed at http://localhost:{port} ?")
    elif r.status_code == 403 and '"ld"' in r.text:
        add(False, "The tunnel reaches LeadDesk, but there is NO Cloudflare Access login in front of it. LeadDesk refused the "
                   "request itself — still, add the Access application (step 3) so strangers never reach the laptop.")
    elif r.status_code == 200 and '"ld"' in r.text:
        add(False, "Reachable without any login — remote access must not stay like this. Add the Access application (step 3).")
    else:
        add(False, f"Unexpected answer from {url}: HTTP {r.status_code}")
    return out
