"""One-click phone access through Cloudflare — no domain needed, free.

How the pieces fit:
    phone ──https──► leaddesk-phone.<you>.workers.dev   (login = "cloudflare": Cloudflare Access email login first;
                         │                               login = "key": no Zero Trust / no card — the Worker turns
                         │                               away every data request without a paired phone's key)
                         │  tiny Worker forwards the request
                         ▼
                     Workers VPC ──► Cloudflare Tunnel ◄── cloudflared on this laptop (connects OUTWARDS)
                                                            │
                                                            ▼
                                       LeadDesk phone-only port 127.0.0.1:5578

LeadDesk creates all of this in your free Cloudflare account with one API token you paste once (the token is used
for setup only and is NOT stored). Afterwards it downloads Cloudflare's official connector (cloudflared), keeps it
running while LeadDesk runs, and restarts it if it stops."""
import json
import os
import platform
import re
import secrets
import shutil
import subprocess
import sys
import tarfile
import threading
import time

from . import db

API = "https://api.cloudflare.com/client/v4"
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_DIR = os.environ.get("LEADDESK_DATA") or os.path.join(BASE_DIR, "data")
BIN_DIR = os.path.join(DATA_DIR, "bin")
LOG_FILE = os.path.join(DATA_DIR, "cloudflared.log")
PID_FILE = os.path.join(DATA_DIR, "cloudflared.pid")
IS_WIN = sys.platform.startswith("win")
WORKER_NAME = "leaddesk-phone"
TUNNEL_NAME = "leaddesk"
SERVICE_NAME = "leaddesk-laptop"


def remote_port():
    return int(os.environ.get("LEADDESK_REMOTE_PORT") or int(os.environ.get("LEADDESK_PORT", 5577)) + 1)


# The Worker that sits on your workers.dev address. Cloudflare Access checks the login BEFORE this code runs; LeadDesk
# checks Cloudflare's signed login token again on the laptop.
WORKER_JS = r"""// LeadDesk phone gateway — forwards requests from your phone to LeadDesk on your laptop through Cloudflare Tunnel.
export default {
  async fetch(request, env) {
    const url = new URL(request.url);
    /*KEY_FILTER*/
    const h = new Headers(request.headers);
    const ip = request.headers.get('CF-Connecting-IP') || '';
    h.set('X-LeadDesk-Access-Jwt', request.headers.get('Cf-Access-Jwt-Assertion') || '');
    h.set('X-LeadDesk-Client-Ip', ip);
    h.set('X-LeadDesk-Country', (request.cf && request.cf.country) || '');
    h.set('X-Forwarded-For', ip);
    h.set('X-Forwarded-Host', url.host);
    h.set('X-Forwarded-Proto', 'https');
    const init = { method: request.method, headers: h, redirect: 'manual' };
    if (request.method !== 'GET' && request.method !== 'HEAD') init.body = request.body;
    try {
      return await env.LEADDESK.fetch('http://leaddesk.laptop' + url.pathname + url.search, init);
    } catch (e) {
      return new Response(JSON.stringify({ ok: false, ld: 'laptop_offline',
        error: 'Your laptop is not reachable right now. Is it switched on, awake, and is LeadDesk open?' }),
        { status: 502, headers: { 'content-type': 'application/json', 'cache-control': 'no-store' } });
    }
  },
};
"""

# "key" mode (no Zero Trust, so no card): strangers are turned away at Cloudflare, before anything reaches the laptop.
# Only the app's own files, pairing and the ping are open; every other request must carry a paired phone's key —
# and LeadDesk then checks that key itself (only a hash of it exists, on this laptop).
KEY_FILTER_JS = r"""const p = url.pathname;
    const deny = (s, ld, error) => new Response(JSON.stringify({ ok: false, ld, error }),
      { status: s, headers: { 'content-type': 'application/json', 'cache-control': 'no-store' } });
    if (!(p === '/' || p === '/m' || p.startsWith('/m/') || p.startsWith('/api/'))) return deny(404, 'not_found', 'Not found');
    const open = p === '/api/m/pair' || p === '/api/m/ping';
    if (p.startsWith('/api/') && !open && !/^Bearer ld_[A-Za-z0-9_-]{20,100}$/.test(request.headers.get('Authorization') || ''))
      return deny(401, 'unpaired', 'This phone is not paired. Pair it from the laptop: Settings → Phone app.');"""


def worker_js(login="cloudflare"):
    return WORKER_JS.replace("/*KEY_FILTER*/", KEY_FILTER_JS if login == "key" else "")


class CFError(Exception):
    def __init__(self, step, msg):
        super().__init__(msg)
        self.step, self.msg = step, msg


PERM_HINT = {
    "accounts": "Account Settings → Read",
    "org": "Access: Organizations, Identity Providers, and Groups → Read",
    "subdomain": "Workers Scripts → Edit",
    "tunnel": "Cloudflare Tunnel → Edit",
    "vpc": "Connectivity Directory → Admin",
    "worker": "Workers Scripts → Edit",
    "access": "Access: Apps and Policies → Edit",
}


def _call(token, method, path, step, **kw):
    import requests
    headers = {"Authorization": f"Bearer {token}"}
    if "json" in kw:
        headers["Content-Type"] = "application/json"
    try:
        r = requests.request(method, API + path, headers=headers, timeout=40, **kw)
    except Exception as e:
        raise CFError(step, f"Could not reach Cloudflare ({str(e)[:100]}). Check the laptop's internet connection.")
    try:
        j = r.json()
    except Exception:
        raise CFError(step, f"Cloudflare answered with HTTP {r.status_code}.")
    if not j.get("success", False):
        errs = j.get("errors") or []
        msg = "; ".join(str(e.get("message", e)) for e in errs)[:300] or f"HTTP {r.status_code}"
        codes = {e.get("code") for e in errs if isinstance(e, dict)}
        if r.status_code in (401, 403) or codes & {10000, 9109, 10001}:
            raise CFError(step, f"The API token is missing a permission: add “{PERM_HINT.get(step, step)}” to it. "
                                f"(Cloudflare said: {msg})")
        e = CFError(step, msg)
        e.status, e.codes = r.status_code, codes
        raise e
    return j.get("result"), j


# ====================================================================== setup (runs in a background thread)
_progress = {"running": False, "steps": [], "error": None, "done": False}
_plock = threading.Lock()
STEPS = [("accounts", "Open your Cloudflare account"), ("org", "Find your Zero Trust team"),
         ("subdomain", "Get your free workers.dev address"), ("tunnel", "Create the secure tunnel"),
         ("connector", "Install and start the connector on this laptop"), ("vpc", "Connect the tunnel to LeadDesk"),
         ("worker", "Put the phone gateway online"), ("access", "Allow only your email to sign in"),
         ("publish", "Switch the address on"), ("check", "Check it like a stranger would")]


def steps_for(login):
    return [(k, l) for k, l in STEPS if not (login == "key" and k in ("org", "access"))]


def progress():
    with _plock:
        return json.loads(json.dumps(_progress))


def _step(key, state, note=None):
    with _plock:
        for s in _progress["steps"]:
            if s["key"] == key:
                s["state"] = state
                if note is not None:
                    s["note"] = note


def start_setup(token, email, account_id=None, login="cloudflare"):
    token = (token or "").strip()
    email = (email or "").strip().lower()
    login = "key" if login == "key" else "cloudflare"
    if not token or len(token) < 20:
        raise ValueError("Paste the API token you created in Cloudflare.")
    if login == "cloudflare" and not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email):
        raise ValueError("Enter the email address you want to sign in with on your phone.")
    with _plock:
        if _progress["running"]:
            raise ValueError("Setup is already running.")
        _progress.update({"running": True, "done": False, "error": None,
                          "steps": [{"key": k, "label": l, "state": "todo", "note": ""} for k, l in steps_for(login)]})
    threading.Thread(target=_run_setup, args=(token, email, (account_id or "").strip(), login), daemon=True).start()


def _run_setup(token, email, account_id, login="cloudflare"):
    cur = None
    try:
        res = setup(token, email, account_id, on_step=lambda k, st, note=None: _step(k, st, note), login=login)
        with _plock:
            _progress["done"] = True
            _progress["result"] = res
    except CFError as e:
        _step(e.step, "error", e.msg)
        with _plock:
            _progress["error"] = e.msg
    except Exception as e:  # pragma: no cover - unexpected
        with _plock:
            for s in _progress["steps"]:
                if s["state"] == "doing":
                    cur = s["key"]
                    s["state"], s["note"] = "error", str(e)[:300]
            _progress["error"] = str(e)[:300]
    finally:
        with _plock:
            _progress["running"] = False


def setup(token, email, account_id="", on_step=lambda *a, **k: None, connector=True, login="cloudflare"):
    """The whole setup. Safe to run again: everything is found and reused or updated, never duplicated.
    login="key": no Zero Trust (Cloudflare asks for card details there) — no email login page; the Worker and LeadDesk
    let only paired phones in."""
    st = lambda k, s, n=None: on_step(k, s, n)  # noqa: E731
    cfg = dict(db.get_setting("cloudflare", {}) or {})
    acct_name = ""

    # 1. account
    st("accounts", "doing")
    if not account_id:
        accts, _ = _call(token, "GET", "/accounts?per_page=50", "accounts")
        if not accts:
            raise CFError("accounts", "This token cannot see any account. Paste your Account ID too (Cloudflare home → "
                                      "your account → Account ID on the right).")
        account_id = accts[0]["id"]
        acct_name = accts[0].get("name", "")
        st("accounts", "ok", acct_name)
    else:
        st("accounts", "ok")
    a = f"/accounts/{account_id}"

    # 2. Zero Trust team (needed for the login page) — skipped in "key" mode
    team = ""
    if login != "key":
        st("org", "doing")
        try:
            org, _ = _call(token, "GET", f"{a}/access/organizations", "org")
        except CFError as e:
            if getattr(e, "status", 0) == 404 or "not found" in e.msg.lower() or "organization" in e.msg.lower():
                raise CFError("org", "Zero Trust is not switched on yet. In Cloudflare open “Zero Trust”, choose a team "
                                     "name and the Free plan, then press Connect again.")
            raise
        team_domain = (org or {}).get("auth_domain") or ""
        team = team_domain.replace(".cloudflareaccess.com", "")
        if not team:
            raise CFError("org", "Zero Trust is not switched on yet. In Cloudflare open “Zero Trust”, choose a team name "
                                 "and the Free plan, then press Connect again.")
        st("org", "ok", team)

    # 3. workers.dev subdomain for the account
    st("subdomain", "doing")
    sub = None
    try:
        r, _ = _call(token, "GET", f"{a}/workers/subdomain", "subdomain")
        sub = (r or {}).get("subdomain")
    except CFError as e:
        if "permission" in e.msg:
            raise
    if not sub:
        base = re.sub(r"[^a-z0-9-]", "", (team or acct_name.split("@")[0].split("'")[0]).lower())[:40] or "leaddesk"
        for cand in (base, f"{base}-{secrets.token_hex(2)}", f"leaddesk-{secrets.token_hex(3)}"):
            try:
                r, _ = _call(token, "PUT", f"{a}/workers/subdomain", "subdomain", json={"subdomain": cand})
                sub = (r or {}).get("subdomain") or cand
                break
            except CFError as e:
                if "permission" in e.msg:
                    raise
                continue
    if not sub:
        raise CFError("subdomain", "Could not create a workers.dev address. Open Workers & Pages once in Cloudflare, "
                                   "then press Connect again.")
    host = f"{WORKER_NAME}.{sub}.workers.dev"
    st("subdomain", "ok", host)

    # 4. tunnel
    st("tunnel", "doing")
    tunnels, _ = _call(token, "GET", f"{a}/cfd_tunnel?name={TUNNEL_NAME}&is_deleted=false", "tunnel")
    if tunnels:
        tunnel_id = tunnels[0]["id"]
    else:
        t, _ = _call(token, "POST", f"{a}/cfd_tunnel", "tunnel",
                     json={"name": TUNNEL_NAME, "config_src": "cloudflare"})
        tunnel_id = t["id"]
    tunnel_token, _ = _call(token, "GET", f"{a}/cfd_tunnel/{tunnel_id}/token", "tunnel")
    if isinstance(tunnel_token, dict):
        tunnel_token = tunnel_token.get("token")
    st("tunnel", "ok")
    cfg.update({"account_id": account_id, "tunnel_id": tunnel_id, "tunnel_token": tunnel_token, "team": team,
                "hostname": host, "email": email})
    db.set_setting("cloudflare", cfg)

    # 5. connector on this laptop
    st("connector", "doing")
    if connector:
        try:
            ensure_binary()
        except Exception as e:
            raise CFError("connector", f"Could not download Cloudflare's connector: {str(e)[:150]}")
        start_connector()
        if not wait_connected(75):
            raise CFError("connector", "The connector started but could not connect to Cloudflare. Check that the "
                                       "laptop's internet works and no firewall blocks cloudflared. " + last_log_error())
    st("connector", "ok")

    # 6. Workers VPC service → this laptop's phone-only port
    st("vpc", "doing")
    body = {"type": "http", "name": SERVICE_NAME, "http_port": remote_port(),
            "host": {"ipv4": "127.0.0.1", "network": {"tunnel_id": tunnel_id}}}
    services, _ = _call(token, "GET", f"{a}/connectivity/directory/services?per_page=100", "vpc")
    existing = next((s for s in (services or []) if s.get("name") == SERVICE_NAME), None)
    if existing:
        sid = existing.get("service_id") or existing.get("id")
        _call(token, "PUT", f"{a}/connectivity/directory/services/{sid}", "vpc", json=body)
    else:
        r, _ = _call(token, "POST", f"{a}/connectivity/directory/services", "vpc", json=body)
        sid = r.get("service_id") or r.get("id")
    cfg["service_id"] = sid
    st("vpc", "ok")

    # 7. the Worker (workers.dev stays OFF until the login rule exists)
    st("worker", "doing")
    meta = {"main_module": "worker.js", "compatibility_date": "2026-11-01",
            "bindings": [{"type": "vpc_service", "name": "LEADDESK", "service_id": sid}]}
    files = {"metadata": (None, json.dumps(meta), "application/json"),
             "worker.js": ("worker.js", worker_js(login), "application/javascript+module")}
    _call(token, "PUT", f"{a}/workers/scripts/{WORKER_NAME}", "worker", files=files)
    st("worker", "ok")

    # 8. Cloudflare Access: only your email — skipped in "key" mode
    aud = ""
    if login != "key":
        st("access", "doing")
        policy = {"name": "Only me", "decision": "allow", "include": [{"email": {"email": email}}]}
        app_body = {"name": "LeadDesk phone", "type": "self_hosted", "domain": host, "session_duration": "720h",
                    "app_launcher_visible": False, "auto_redirect_to_identity": False, "policies": [policy]}
        apps, _ = _call(token, "GET", f"{a}/access/apps?per_page=200", "access")
        found = next((x for x in (apps or []) if (x.get("domain") or "").lower() == host.lower()), None)
        if found:
            app, _ = _call(token, "PUT", f"{a}/access/apps/{found['id']}", "access", json=app_body)
        else:
            app, _ = _call(token, "POST", f"{a}/access/apps", "access", json=app_body)
        aud = (app or {}).get("aud") or (found or {}).get("aud")
        if not aud:
            raise CFError("access", "Cloudflare did not return the application tag (AUD).")
        cfg.update({"aud": aud, "access_app_id": (app or found or {}).get("id")})
        st("access", "ok", email)

    # 9. switch the workers.dev address on
    st("publish", "doing")
    _call(token, "POST", f"{a}/workers/scripts/{WORKER_NAME}/subdomain", "worker",
          json={"enabled": True, "previews_enabled": False})
    cfg["connected_at"] = db.now()
    cfg["login"] = login
    db.set_setting("cloudflare", cfg)
    rcfg = dict(db.get_setting("remote", {}) or {})
    rcfg.update({"mode": "cloudflare", "via": "workers", "login": login, "public_url": f"https://{host}", "cf_team": team,
                 "cf_aud": aud})
    db.set_setting("remote", rcfg)
    st("publish", "ok", f"https://{host}")

    # 10. self-check (a fresh workers.dev address can take a minute to appear)
    st("check", "doing")
    from . import remote
    ok_msg = None
    for _ in range(8 if connector else 1):
        res = remote.self_check()
        good = [c for c in res["checks"] if c["ok"]]
        bad = [c for c in res["checks"] if c["ok"] is False]
        if good and not bad:
            ok_msg = good[-1]["text"]
            break
        time.sleep(8)
    st("check", "ok" if ok_msg else "warn", ok_msg or "The address is new — Cloudflare can take a few minutes to "
                                                      "switch it on. Press “Run security check” again shortly.")
    return {"url": f"https://{host}", "team": team}


# ====================================================================== the connector (cloudflared)
_proc = None
_want_running = False
_mon = None
_started_at = 0.0


def _asset():
    mach = platform.machine().lower()
    arm = mach in ("arm64", "aarch64")
    if IS_WIN:
        return "cloudflared-windows-amd64.exe", "cloudflared.exe"
    if sys.platform == "darwin":
        return f"cloudflared-darwin-{'arm64' if arm else 'amd64'}.tgz", "cloudflared"
    return f"cloudflared-linux-{'arm64' if arm else 'amd64'}", "cloudflared"


def binary_path():
    _, name = _asset()
    local = os.path.join(BIN_DIR, name)
    if os.path.exists(local):
        return local
    return shutil.which("cloudflared")


def ensure_binary():
    p = binary_path()
    if p:
        return p
    import requests
    asset, name = _asset()
    os.makedirs(BIN_DIR, exist_ok=True)
    url = f"https://github.com/cloudflare/cloudflared/releases/latest/download/{asset}"
    tmp = os.path.join(BIN_DIR, asset + ".part")
    with requests.get(url, stream=True, timeout=120) as r:
        r.raise_for_status()
        with open(tmp, "wb") as f:
            for chunk in r.iter_content(1 << 16):
                f.write(chunk)
    if os.path.getsize(tmp) < 5_000_000:
        os.remove(tmp)
        raise RuntimeError("the download looks incomplete")
    dest = os.path.join(BIN_DIR, name)
    if asset.endswith(".tgz"):
        with tarfile.open(tmp) as t:
            member = next(m for m in t.getmembers() if m.name.endswith("cloudflared"))
            with t.extractfile(member) as src, open(dest, "wb") as out:
                shutil.copyfileobj(src, out)
        os.remove(tmp)
    else:
        os.replace(tmp, dest)
    if not IS_WIN:
        os.chmod(dest, 0o755)
    return dest


def _kill_stale():
    try:
        pid = int(open(PID_FILE).read().strip())
    except Exception:
        return
    try:
        if IS_WIN:
            out = subprocess.run(["tasklist", "/FI", f"PID eq {pid}", "/NH"], capture_output=True, text=True,
                                 creationflags=0x08000000).stdout
            if "cloudflared" in out.lower():
                subprocess.run(["taskkill", "/PID", str(pid), "/F"], capture_output=True, creationflags=0x08000000)
        else:
            with open(f"/proc/{pid}/cmdline", "rb") as f:
                if b"cloudflared" in f.read():
                    os.kill(pid, 15)
    except Exception:
        pass


def start_connector():
    """Start (or restart) cloudflared with the saved tunnel token. Runs as a hidden background process."""
    global _proc, _want_running, _mon, _started_at
    cfg = db.get_setting("cloudflare", {}) or {}
    if not cfg.get("tunnel_token"):
        return False
    stop_connector()
    _kill_stale()
    exe = ensure_binary()
    os.makedirs(DATA_DIR, exist_ok=True)
    env = dict(os.environ, TUNNEL_TOKEN=cfg["tunnel_token"])  # the token never appears in the process list
    log = open(LOG_FILE, "w", encoding="utf-8", errors="replace")
    kw = {"creationflags": 0x08000000} if IS_WIN else {}
    _proc = subprocess.Popen([exe, "tunnel", "--no-autoupdate", "--loglevel", "info", "run"], env=env,
                             stdout=log, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL, **kw)
    _started_at = time.time()
    with open(PID_FILE, "w") as f:
        f.write(str(_proc.pid))
    _want_running = True
    if not _mon or not _mon.is_alive():
        _mon = threading.Thread(target=_monitor, daemon=True, name="cloudflared-monitor")
        _mon.start()
    return True


def stop_connector():
    global _proc, _want_running
    _want_running = False
    p, _proc = _proc, None
    if p and p.poll() is None:
        try:
            p.terminate()
            p.wait(8)
        except Exception:
            try:
                p.kill()
            except Exception:
                pass
    try:
        os.remove(PID_FILE)
    except Exception:
        pass


def _monitor():
    backoff = 5
    while True:
        time.sleep(5)
        if not _want_running:
            continue
        if _proc is None or _proc.poll() is not None:
            time.sleep(backoff)
            if _want_running:
                try:
                    start_connector()
                except Exception as e:
                    print("cloudflared restart failed:", e)
                backoff = min(backoff * 2, 300)
        elif time.time() - _started_at > 120:
            backoff = 5


def _log_text():
    try:
        with open(LOG_FILE, encoding="utf-8", errors="replace") as f:
            return f.read()[-20000:]
    except Exception:
        return ""


def last_log_error():
    lines = [l for l in _log_text().splitlines() if " ERR " in l or "error" in l.lower()]
    return ("Last message: " + lines[-1][-200:]) if lines else ""


def connected():
    if _proc is None or _proc.poll() is not None:
        return False
    return "Registered tunnel connection" in _log_text()


def wait_connected(seconds):
    end = time.time() + seconds
    while time.time() < end:
        if connected():
            return True
        if _proc is not None and _proc.poll() is not None:
            return False
        time.sleep(1.5)
    return connected()


def status():
    cfg = db.get_setting("cloudflare", {}) or {}
    return {"configured": bool(cfg.get("tunnel_token") and cfg.get("aud")), "url": f"https://{cfg['hostname']}" if cfg.get("hostname") else None,
            "email": cfg.get("email"), "team": cfg.get("team"), "connected_at": cfg.get("connected_at"),
            "connector": {"installed": bool(binary_path()), "running": bool(_proc and _proc.poll() is None),
                          "connected": connected(), "error": last_log_error() if _proc and not connected() else ""}}


def autostart():
    """Called when LeadDesk starts: bring the tunnel up if phone access was set up this way."""
    cfg = db.get_setting("cloudflare", {}) or {}
    rcfg = db.get_setting("remote", {}) or {}
    if cfg.get("tunnel_token") and rcfg.get("mode") == "cloudflare" and rcfg.get("via") == "workers":
        def go():
            try:
                start_connector()
            except Exception as e:
                print("Could not start the Cloudflare connector:", e)
        threading.Thread(target=go, daemon=True).start()


def disconnect():
    """Stop the connector and switch phone access off on this laptop (the Cloudflare items stay, harmless)."""
    stop_connector()
    rcfg = dict(db.get_setting("remote", {}) or {})
    rcfg["mode"] = "off"
    db.set_setting("remote", rcfg)
