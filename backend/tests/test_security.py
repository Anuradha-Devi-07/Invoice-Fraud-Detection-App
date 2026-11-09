from datetime import timedelta

from app.auth.security import create_token, decode_token, hash_password, verify_password


def test_hash_and_verify_round_trip():
    stored = hash_password("S3cure-pass!")
    assert stored.startswith("scrypt$")
    assert "S3cure-pass!" not in stored
    assert verify_password("S3cure-pass!", stored)


def test_wrong_password_rejected():
    assert not verify_password("wrong-pass", hash_password("right-pass"))


def test_same_password_gets_different_salt():
    assert hash_password("same-password") != hash_password("same-password")


def test_malformed_hash_is_rejected_not_crashing():
    assert not verify_password("x", "not-a-hash")
    assert not verify_password("x", "bcrypt$1$2$3$abc$def")


def test_token_round_trip():
    assert decode_token(create_token(42, "admin")) == 42


def test_expired_token_rejected():
    assert decode_token(create_token(42, "user", expires_in=timedelta(seconds=-1))) is None


def test_tampered_token_rejected():
    token = create_token(42, "user")
    header, payload, signature = token.split(".")
    assert decode_token(f"{header}.{payload}.{signature[:-2]}xx") is None
    assert decode_token("garbage") is None
