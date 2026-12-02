"""Push notifications to your phone.

* Web Push (built into the phone app): end-to-end encrypted (RFC 8291) and signed with this laptop's own key
  (VAPID, RFC 8292). Google / Apple only deliver the sealed message — they cannot read it.
* ntfy (optional fallback): a free notification app. Messages go through the public ntfy server, so LeadDesk only
  sends short, non-personal text there (counts, never names or phone numbers)."""
import base64
import json
import os
import struct
import time
from urllib.parse import urlparse

from . import db


def b64u(b):
    return base64.urlsafe_b64encode(b).rstrip(b"=").decode()


def unb64u(s):
    s = s.strip()
    return base64.urlsafe_b64decode(s + "=" * (-len(s) % 4))


# ------------------------------------------------------------------ VAPID (this laptop's signing key)
def vapid_keys():
    """{"private_pem": ..., "public": base64url uncompressed P-256 point} — created once, kept in the database."""
    from cryptography.hazmat.primitives import serialization
    from cryptography.hazmat.primitives.asymmetric import ec
    k = db.get_setting("vapid") or {}
    if k.get("private_pem") and k.get("public"):
        return k
    priv = ec.generate_private_key(ec.SECP256R1())
    pem = priv.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8,
                             serialization.NoEncryption()).decode()
    pub = priv.public_key().public_bytes(serialization.Encoding.X962, serialization.PublicFormat.UncompressedPoint)
    k = {"private_pem": pem, "public": b64u(pub), "created_at": db.now()}
    db.set_setting("vapid", k)
    return k


def _contact():
    email = ((db.get_setting("profile", {}) or {}).get("email") or "").strip()
    return f"mailto:{email}" if "@" in email else "mailto:leaddesk@example.com"


def vapid_auth(endpoint, keys=None, now=None):
    """Authorization header value for a push service: 'vapid t=<ES256 JWT>, k=<public key>'."""
    from cryptography.hazmat.primitives import hashes, serialization
    from cryptography.hazmat.primitives.asymmetric import ec
    from cryptography.hazmat.primitives.asymmetric.utils import decode_dss_signature
    keys = keys or vapid_keys()
    u = urlparse(endpoint)
    header = b64u(json.dumps({"typ": "JWT", "alg": "ES256"}, separators=(",", ":")).encode())
    claims = {"aud": f"{u.scheme}://{u.netloc}", "exp": int((now or time.time()) + 12 * 3600), "sub": _contact()}
    payload = b64u(json.dumps(claims, separators=(",", ":")).encode())
    signing_input = f"{header}.{payload}".encode()
    priv = serialization.load_pem_private_key(keys["private_pem"].encode(), password=None)
    der = priv.sign(signing_input, ec.ECDSA(hashes.SHA256()))
    r, s = decode_dss_signature(der)
    sig = r.to_bytes(32, "big") + s.to_bytes(32, "big")
    return f"vapid t={header}.{payload}.{b64u(sig)}, k={keys['public']}"


# ------------------------------------------------------------------ RFC 8291 message encryption (aes128gcm)
def _hmac(key, data):
    import hmac
    import hashlib
    return hmac.new(key, data, hashlib.sha256).digest()


def encrypt(plaintext, ua_public_b64, auth_b64, _sender_private=None, _salt=None, rs=4096):
    """Encrypt one push message for the phone's subscription keys (p256dh, auth)."""
    from cryptography.hazmat.primitives import serialization
    from cryptography.hazmat.primitives.asymmetric import ec
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM
    ua_public = unb64u(ua_public_b64)
    auth = unb64u(auth_b64)
    ua_key = ec.EllipticCurvePublicKey.from_encoded_point(ec.SECP256R1(), ua_public)
    as_priv = _sender_private or ec.generate_private_key(ec.SECP256R1())
    as_public = as_priv.public_key().public_bytes(serialization.Encoding.X962, serialization.PublicFormat.UncompressedPoint)
    salt = _salt or os.urandom(16)
    ecdh = as_priv.exchange(ec.ECDH(), ua_key)
    prk_key = _hmac(auth, ecdh)
    ikm = _hmac(prk_key, b"WebPush: info\x00" + ua_public + as_public + b"\x01")
    prk = _hmac(salt, ikm)
    cek = _hmac(prk, b"Content-Encoding: aes128gcm\x00\x01")[:16]
    nonce = _hmac(prk, b"Content-Encoding: nonce\x00\x01")[:12]
    if len(plaintext) + 17 > rs:
        raise ValueError("Push message too long")
    ct = AESGCM(cek).encrypt(nonce, plaintext + b"\x02", None)
    return salt + struct.pack("!IB", rs, len(as_public)) + as_public + ct


def send_webpush(sub, data, ttl=24 * 3600, urgency="normal", topic=None):
    """→ "ok" | "gone" (subscription expired — forget it) | "error: …"."""
    import requests
    try:
        body = encrypt(json.dumps(data, ensure_ascii=False).encode(), sub["keys"]["p256dh"], sub["keys"]["auth"])
        headers = {"Content-Encoding": "aes128gcm", "Content-Type": "application/octet-stream", "TTL": str(ttl),
                   "Urgency": urgency, "Authorization": vapid_auth(sub["endpoint"])}
        if topic:
            headers["Topic"] = topic[:32]
        r = requests.post(sub["endpoint"], data=body, headers=headers, timeout=15)
        if r.status_code in (200, 201, 202):
            return "ok"
        if r.status_code in (404, 410):
            return "gone"
        return f"error: {r.status_code} {r.text[:120]}"
    except Exception as e:
        return f"error: {e}"


# ------------------------------------------------------------------ ntfy (optional)
def send_ntfy(server, topic, title, body, click=None, tags=None, priority=3):
    import requests
    if not topic:
        return "error: no topic"
    try:
        headers = {"Title": title.encode("utf-8").decode("latin-1", "ignore"), "Priority": str(priority)}
        if tags:
            headers["Tags"] = tags
        if click:
            headers["Click"] = click
        r = requests.post((server or "https://ntfy.sh").rstrip("/") + "/" + topic, data=body.encode("utf-8"),
                          headers=headers, timeout=15)
        return "ok" if r.status_code == 200 else f"error: {r.status_code}"
    except Exception as e:
        return f"error: {e}"
