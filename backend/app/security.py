import os, hmac, hashlib, secrets
SECRET = os.environ.get("APP_SECRET", "dev-solo-local").encode()

try:
    from argon2 import PasswordHasher
    _ph = PasswordHasher()
except Exception:  # sin argon2-cffi se usa scrypt (estándar)
    _ph = None

def hash_pw(pw: str) -> str:
    if _ph: return _ph.hash(pw)
    salt = secrets.token_bytes(16)
    h = hashlib.scrypt(pw.encode(), salt=salt, n=2**14, r=8, p=1)
    return "scrypt$" + salt.hex() + "$" + h.hex()

def check_pw(pw: str, stored: str) -> bool:
    if stored.startswith("$argon2"):
        try: return bool(_ph and _ph.verify(stored, pw))
        except Exception: return False
    try:
        _, salt, h = stored.split("$")
        c = hashlib.scrypt(pw.encode(), salt=bytes.fromhex(salt), n=2**14, r=8, p=1)
        return hmac.compare_digest(c.hex(), h)
    except Exception:
        return False

def token_hash(token):
    return hmac.new(SECRET, token.encode(), hashlib.sha256).hexdigest()
