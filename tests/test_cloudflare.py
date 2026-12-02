"""No-domain phone access (Cloudflare workers.dev + Workers VPC + Tunnel + Access), with a fake Cloudflare API.
Also checks that the phone-only port can never be mistaken for this laptop's own browser."""
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault("LEADDESK_DB", os.path.join(tempfile.mkdtemp(), "t.db"))
os.environ["LEADDESK_NO_BROWSER"] = "1"
import jwt  # noqa: E402
import pytest  # noqa: E402
import requests  # noqa: E402
from cryptography.hazmat.primitives.asymmetric import rsa  # noqa: E402

import app as A  # noqa: E402
from core import cloudflare, db, remote, seed  # noqa: E402

seed.seed()
C = A.app.test_client()
ACC, TEAM, AUD, TUN, SID = "acc123", "hingteam", "b" * 64, "tun-1", "svc-1"
KEY = rsa.generate_private_key(public_exponent=65537, key_size=2048)


class FakeCF:
    """Records calls; answers like the Cloudflare API. `existing=True` simulates a second run."""

    def __init__(self, existing=False, deny=None, no_org=False):
        self.calls, self.existing, self.deny, self.no_org = [], existing, deny, no_org

    def __call__(self, method, url, headers=None, json=None, files=None, **kw):
        path = url.replace(cloudflare.API, "")
        self.calls.append((method, path, json, files))
        r = requests.Response()
        r.status_code = 200

        def out(result, ok=True, status=200, errors=None):
            r.status_code = status
            r._content = __import__("json").dumps({"success": ok, "result": result, "errors": errors or []}).encode()
            return r
        if self.deny and self.deny in path:
            return out(None, False, 403, [{"code": 10000, "message": "Authentication error"}])
        if path.startswith("/accounts?"):
            return out([{"id": ACC, "name": "Shri Ram Hing"}])
        if path.endswith("/access/organizations"):
            if self.no_org:
                return out(None, False, 404, [{"code": 12130, "message": "access.api.error.not_found"}])
            return out({"auth_domain": f"{TEAM}.cloudflareaccess.com"})
        if path.endswith("/workers/subdomain") and method == "GET":
            return out({"subdomain": TEAM})
        if "/cfd_tunnel?" in path:
            return out([{"id": TUN}] if self.existing else [])
        if path.endswith("/cfd_tunnel") and method == "POST":
            return out({"id": TUN})
        if path.endswith(f"/cfd_tunnel/{TUN}/token"):
            return out("tunnel-secret-token")
        if "/connectivity/directory/services" in path and method == "GET":
            return out([{"name": cloudflare.SERVICE_NAME, "service_id": SID}] if self.existing else [])
        if "/connectivity/directory/services" in path:
            return out({"service_id": SID})
        if path.endswith(f"/workers/scripts/{cloudflare.WORKER_NAME}"):
            return out({"id": cloudflare.WORKER_NAME})
        if path.endswith("/access/apps?per_page=200"):
            host = f"{cloudflare.WORKER_NAME}.{TEAM}.workers.dev"
            return out([{"id": "app-1", "domain": host, "aud": AUD}] if self.existing else [])
        if "/access/apps" in path:
            return out({"id": "app-1", "aud": AUD})
        if path.endswith("/subdomain"):
            return out({"enabled": True})
        return out(None, False, 404, [{"code": 7003, "message": f"unexpected {method} {path}"}])


@pytest.fixture
def fake(monkeypatch):
    monkeypatch.setattr(remote, "self_check", lambda: {"checks": [{"ok": True, "text": "protected"}]})
    db.set_setting("cloudflare", {})
    db.set_setting("remote", {"mode": "off"})

    def make(**kw):
        f = FakeCF(**kw)
        monkeypatch.setattr(requests, "request", f)
        return f
    return make


def test_setup_creates_everything_in_order(fake):
    f = fake()
    res = cloudflare.setup("t" * 40, "owner@hing.in", connector=False)
    host = f"{cloudflare.WORKER_NAME}.{TEAM}.workers.dev"
    assert res == {"url": f"https://{host}", "team": TEAM}
    seq = [(m, re.sub(r"\?.*", "", p)) for m, p, _, _ in f.calls]
    order = [i for i, (m, p) in enumerate(seq) if (m, p) in {
        ("POST", f"/accounts/{ACC}/cfd_tunnel"), ("POST", f"/accounts/{ACC}/connectivity/directory/services"),
        ("PUT", f"/accounts/{ACC}/workers/scripts/{cloudflare.WORKER_NAME}"), ("POST", f"/accounts/{ACC}/access/apps"),
        ("POST", f"/accounts/{ACC}/workers/scripts/{cloudflare.WORKER_NAME}/subdomain")}]
    assert len(order) == 5 and order == sorted(order)  # the address is switched on only after the login rule exists
    vpc = next(j for m, p, j, _ in f.calls if m == "POST" and "directory/services" in p)
    assert vpc["host"] == {"ipv4": "127.0.0.1", "network": {"tunnel_id": TUN}} and vpc["http_port"] == remote.remote_port()
    meta = json.loads(next(fl for m, p, _, fl in f.calls if fl)["metadata"][1])
    assert meta["bindings"] == [{"type": "vpc_service", "name": "LEADDESK", "service_id": SID}]
    app_body = next(j for m, p, j, _ in f.calls if m == "POST" and p.endswith("/access/apps"))
    assert app_body["domain"] == host and app_body["policies"][0]["include"] == [{"email": {"email": "owner@hing.in"}}]
    rc = db.get_setting("remote")
    assert rc["mode"] == "cloudflare" and rc["via"] == "workers" and rc["cf_aud"] == AUD and rc["cf_team"] == TEAM
    assert "t" * 40 not in json.dumps(db.get_setting("cloudflare"))  # the setup key is never stored


def test_setup_again_reuses_instead_of_duplicating(fake):
    f = fake(existing=True)
    cloudflare.setup("t" * 40, "owner@hing.in", connector=False)
    posts = [p for m, p, _, _ in f.calls if m == "POST" and not p.endswith("/subdomain")]
    assert posts == []  # tunnel, service and login rule are found and updated, never created twice


def test_missing_permission_names_the_fix(fake):
    fake(deny="/cfd_tunnel")
    with pytest.raises(cloudflare.CFError) as e:
        cloudflare.setup("t" * 40, "owner@hing.in", connector=False)
    assert "Cloudflare Tunnel" in e.value.msg and e.value.step == "tunnel"


def test_zero_trust_not_switched_on(fake):
    fake(no_org=True)
    with pytest.raises(cloudflare.CFError) as e:
        cloudflare.setup("t" * 40, "owner@hing.in", connector=False)
    assert "Zero Trust" in e.value.msg


def test_bad_input_rejected():
    with pytest.raises(ValueError):
        cloudflare.start_setup("short", "owner@hing.in")
    with pytest.raises(ValueError):
        cloudflare.start_setup("t" * 40, "not-an-email")


# ---------------------------------------------------------------- the phone-only port
class _Jwks:
    def get_signing_key_from_jwt(self, t):
        class K:
            key = KEY.public_key()
        return K()


def _tok(aud=AUD):
    now = int(time.time())
    return jwt.encode({"aud": [aud], "iss": f"https://{TEAM}.cloudflareaccess.com", "iat": now, "exp": now + 600,
                       "email": "owner@hing.in"}, KEY, algorithm="RS256")


def _phone(path, headers=None, method="get", **kw):
    """A request as it arrives from the Worker: on the phone port, from 127.0.0.1 (cloudflared)."""
    return getattr(C, method)(path, base_url=f"http://leaddesk.laptop:{remote.remote_port()}", headers=headers or {}, **kw)


def test_phone_port_is_never_treated_as_this_laptop():
    db.set_setting("remote", {"mode": "cloudflare", "via": "workers", "public_url": "https://x.workers.dev",
                              "cf_team": TEAM, "cf_aud": AUD})
    remote._jwks[TEAM] = _Jwks()
    remote._fails.clear(); remote._blocked.clear()
    # even pretending to be localhost with no headers at all, the phone port is remote → needs a login
    r = C.get("/api/leads", base_url=f"http://localhost:{remote.remote_port()}")
    assert r.status_code == 403
    assert _phone("/api/m/admin").status_code == 403
    # with a valid Cloudflare login but no paired phone → still refused
    assert _phone("/api/leads", {"X-LeadDesk-Access-Jwt": _tok()}).status_code == 401
    # wrong application tag → refused
    assert _phone("/api/m/ping", {"X-LeadDesk-Access-Jwt": _tok(aud="other")}).status_code == 403
    # the phone app's own files load once the login is valid
    assert _phone("/m/", {"X-LeadDesk-Access-Jwt": _tok()}).status_code == 200
    # pair and use it
    code, _ = remote.start_pairing()
    r = _phone("/api/m/pair", {"X-LeadDesk-Access-Jwt": _tok()}, method="post", json={"code": code, "name": "Phone"})
    assert r.status_code == 200
    tok = r.get_json()["token"]
    h = {"X-LeadDesk-Access-Jwt": _tok(), "Authorization": "Bearer " + tok, "X-LeadDesk-Client-Ip": "49.36.1.2"}
    assert _phone("/api/leads", h).status_code == 200
    assert _phone("/api/backup", h).status_code == 403
    row = db.q("SELECT ip FROM remote_log WHERE path='/api/leads' ORDER BY id DESC LIMIT 1", one=True)
    assert row["ip"] == "49.36.1.2"  # the real phone address is logged, not the tunnel's


def test_laptop_browser_unaffected():
    assert C.get("/api/meta").status_code == 200  # port 5577, localhost: the desktop app as before


# ---------------------------------------------------------------- "no card" mode (no Zero Trust, no email login)
def test_key_mode_setup_skips_zero_trust(fake):
    f = fake(no_org=True)  # Zero Trust is NOT switched on in this account
    res = cloudflare.setup("t" * 40, "", connector=False, login="key")
    assert res["url"].endswith(".workers.dev")
    assert not [p for _, p, _, _ in f.calls if "/access/" in p]  # no Zero Trust calls at all
    js = next(fl for m, p, _, fl in f.calls if fl)["worker.js"][1]
    assert "Bearer ld_" in js and "unpaired" in js  # the edge filter is in the uploaded Worker
    rc = db.get_setting("remote")
    assert rc["mode"] == "cloudflare" and rc["login"] == "key" and rc["cf_aud"] == ""
    assert [k for k, _ in cloudflare.steps_for("key")] == ["accounts", "subdomain", "tunnel", "connector", "vpc", "worker",
                                                            "publish", "check"]


def test_key_mode_gate():
    db.set_setting("remote", {"mode": "cloudflare", "via": "workers", "login": "key", "public_url": "https://x.workers.dev"})
    remote._fails.clear(); remote._blocked.clear()
    assert _phone("/m/").status_code == 200                      # app shell, no login page
    assert _phone("/api/leads").status_code == 401               # no phone key → nothing
    assert _phone("/api/leads", {"Authorization": "Bearer ld_" + "x" * 43}).status_code == 401
    code, _ = remote.start_pairing()
    tok = _phone("/api/m/pair", method="post", json={"code": code, "name": "No-card phone"}).get_json()["token"]
    h = {"Authorization": "Bearer " + tok}
    assert _phone("/api/leads", h).status_code == 200
    assert _phone("/api/backup", h).status_code == 403             # laptop-only stays laptop-only
    assert _phone("/api/m/admin", h).status_code == 403
    # anything that did NOT come through the phone port is refused in this mode, even with a valid key
    r = C.get("/api/leads", headers={"Host": "evil.example", "Cf-Ray": "x", "X-Forwarded-For": "1.2.3.4", **h})
    assert r.status_code == 403


def test_worker_ip_headers_only_trusted_on_phone_port():
    db.set_setting("remote", {"mode": "tailscale", "public_url": "https://l.ts.net"})
    remote._fails.clear(); remote._blocked.clear()
    C.get("/api/leads", headers={"Host": "l.ts.net", "X-Forwarded-For": "100.64.0.7", "X-LeadDesk-Client-Ip": "8.8.8.8"})
    row = db.q("SELECT ip FROM remote_log ORDER BY id DESC LIMIT 1", one=True)
    assert row["ip"] == "100.64.0.7"  # a spoofed X-LeadDesk-Client-Ip is ignored off the phone port


NODE_TEST = r"""
const mod = await import(process.argv[2]);
const seen = [];
const env = { LEADDESK: { fetch: async (u, init) => { seen.push(u); return new Response('{"ok":true}', { headers: { 'content-type': 'application/json' } }); } } };
const call = async (path, auth) => (await mod.default.fetch(new Request('https://leaddesk-phone.x.workers.dev' + path,
  { headers: auth ? { Authorization: auth } : {} }), env)).status;
console.log(JSON.stringify({ shell: await call('/m/'), leads: await call('/api/leads'), fakeKey: await call('/api/leads', 'Bearer abc'),
  realKey: await call('/api/leads', 'Bearer ld_' + 'A'.repeat(43)), pair: await call('/api/m/pair'), ping: await call('/api/m/ping'),
  other: await call('/wp-login.php'), reached: seen.length }));
"""


def test_worker_edge_filter_really_blocks_strangers(tmp_path):
    node = shutil.which("node")
    if not node:
        pytest.skip("node not installed")
    (tmp_path / "worker.mjs").write_text(cloudflare.worker_js("key"))
    (tmp_path / "run.mjs").write_text(NODE_TEST)
    r = subprocess.run([node, str(tmp_path / "run.mjs"), (tmp_path / "worker.mjs").as_uri()], capture_output=True, text=True, timeout=30)
    out = json.loads(r.stdout.strip().splitlines()[-1])
    assert out["leads"] == 401 and out["fakeKey"] == 401 and out["other"] == 404   # stopped at Cloudflare
    assert out["shell"] == 200 and out["realKey"] == 200 and out["pair"] == 200 and out["ping"] == 200
    assert out["reached"] == 4  # only shell, real key, pair, ping ever reach the laptop
    assert "Bearer ld_" not in cloudflare.worker_js("cloudflare")  # with the email login, Access stands in front instead
