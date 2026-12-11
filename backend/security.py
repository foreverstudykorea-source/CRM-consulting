import hashlib
import hmac
import secrets
import time
from http.cookies import SimpleCookie

PBKDF2_ITERATIONS = 240_000


def hash_password(password):
    salt = secrets.token_bytes(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, PBKDF2_ITERATIONS)
    return f"pbkdf2_sha256${PBKDF2_ITERATIONS}${salt.hex()}${digest.hex()}"


def verify_password(password, encoded):
    try:
        algorithm, iterations, salt, expected = encoded.split("$", 3)
        if algorithm != "pbkdf2_sha256":
            return False
        digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), bytes.fromhex(salt), int(iterations))
        return hmac.compare_digest(digest.hex(), expected)
    except (ValueError, AttributeError):
        return False


def new_token():
    return secrets.token_urlsafe(32)


def token_hash(token):
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def parse_cookies(header):
    cookie = SimpleCookie()
    cookie.load(header or "")
    return {key: morsel.value for key, morsel in cookie.items()}


def session_cookie(token, max_age, secure):
    value = f"forever_session={token}; Path=/; HttpOnly; SameSite=Lax; Max-Age={max_age}"
    return f"{value}; Secure" if secure else value


def clear_session_cookie(secure):
    value = "forever_session=; Path=/; HttpOnly; SameSite=Lax; Max-Age=0"
    return f"{value}; Secure" if secure else value


def constant_time_equal(left, right):
    return hmac.compare_digest(str(left or ""), str(right or ""))


def utc_timestamp():
    return int(time.time())
