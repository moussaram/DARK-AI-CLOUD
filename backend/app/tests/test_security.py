from app.core.security import (API_KEY_PREFIX, generate_api_key, generate_token, hash_password, hash_token,
                               verify_password)


def test_password_hash_roundtrip_and_salting():
    h1, h2 = hash_password("secret123"), hash_password("secret123")
    assert h1 != h2 and "secret123" not in h1
    assert verify_password("secret123", h1)
    assert not verify_password("autre", h1)


def test_verify_rejects_malformed_hash():
    assert not verify_password("x", "not-a-hash")
    assert not verify_password("x", "bcrypt$1$2$3$4$5")


def test_tokens_are_unique_and_hashed_deterministically():
    assert generate_token() != generate_token()
    assert hash_token("a") == hash_token("a") != hash_token("b")


def test_api_key_format():
    raw, prefix, key_hash = generate_api_key()
    assert raw.startswith(API_KEY_PREFIX) and len(raw) > 40
    assert raw.startswith(prefix) and len(prefix) == 13
    assert key_hash == hash_token(raw) and raw not in key_hash
