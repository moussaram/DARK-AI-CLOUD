"""Primitives de sécurité : mots de passe (scrypt), jetons opaques, clés API."""
import base64
import hashlib
import hmac
import secrets

from app.core.config import get_settings

API_KEY_PREFIX = "dak_live_"
_SCRYPT_R = 8
_SCRYPT_P = 1
_SALT_BYTES = 16
_DK_LEN = 32


def _scrypt(password: str, salt: bytes, n: int, r: int, p: int) -> bytes:
    return hashlib.scrypt(
        password.encode("utf-8"), salt=salt, n=n, r=r, p=p, dklen=_DK_LEN, maxmem=256 * 1024 * 1024
    )


def hash_password(password: str) -> str:
    n = 2 ** get_settings().password_scrypt_log_n
    salt = secrets.token_bytes(_SALT_BYTES)
    digest = _scrypt(password, salt, n, _SCRYPT_R, _SCRYPT_P)
    b64 = lambda b: base64.b64encode(b).decode("ascii")  # noqa: E731
    return f"scrypt${n}${_SCRYPT_R}${_SCRYPT_P}${b64(salt)}${b64(digest)}"


def verify_password(password: str, stored: str) -> bool:
    try:
        scheme, n, r, p, salt_b64, digest_b64 = stored.split("$")
        if scheme != "scrypt":
            return False
        expected = base64.b64decode(digest_b64)
        actual = _scrypt(password, base64.b64decode(salt_b64), int(n), int(r), int(p))
    except (ValueError, TypeError):
        return False
    return hmac.compare_digest(actual, expected)


# Hash factice : permet de dépenser le même temps de calcul quand l'e-mail est inconnu.
_DUMMY_HASH: str | None = None


def burn_password_check(password: str) -> None:
    global _DUMMY_HASH
    if _DUMMY_HASH is None:
        _DUMMY_HASH = hash_password("dummy-password-for-timing")
    verify_password(password, _DUMMY_HASH)


def generate_token() -> str:
    """Jeton opaque à forte entropie (256 bits)."""
    return secrets.token_urlsafe(32)


def hash_token(token: str) -> str:
    """HMAC-SHA256 avec la clé serveur : seul ce hash est stocké en base."""
    key = get_settings().secret_key.encode("utf-8")
    return hmac.new(key, token.encode("utf-8"), hashlib.sha256).hexdigest()


def generate_api_key() -> tuple[str, str, str]:
    """Retourne (clé complète, préfixe affichable, hash). La clé complète n'est jamais stockée."""
    raw = API_KEY_PREFIX + secrets.token_urlsafe(32)
    return raw, raw[:13], hash_token(raw)
