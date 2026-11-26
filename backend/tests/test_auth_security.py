from datetime import timedelta
import pytest
import jwt
from fastapi import HTTPException

from app.core.security import (
    get_password_hash,
    verify_password,
    validate_password_complexity,
    create_access_token,
    create_refresh_token,
    decode_token,
    hash_token_identifier,
)


def test_password_hashing_and_verification():
    """1. Test successful password hashing using Argon2id and subsequent verification."""
    password = "SuperSecurePassword@2026"
    hashed = get_password_hash(password)

    assert hashed is not None
    assert hashed != password
    assert hashed.startswith("$argon2id$")
    assert verify_password(password, hashed) is True


def test_incorrect_password_rejection():
    """2. Test that incorrect password fails verification."""
    password = "CorrectPassword@2026"
    wrong_password = "WrongPassword@2026"
    hashed = get_password_hash(password)

    assert verify_password(wrong_password, hashed) is False
    assert verify_password("", hashed) is False


def test_password_complexity_rules():
    """Test enterprise password complexity constraints."""
    # Too short (< 8 chars)
    valid, err = validate_password_complexity("Ab1!")
    assert valid is False
    assert "at least 8 characters" in err

    # No uppercase
    valid, err = validate_password_complexity("password123!")
    assert valid is False
    assert "uppercase" in err

    # No lowercase
    valid, err = validate_password_complexity("PASSWORD123!")
    assert valid is False
    assert "lowercase" in err

    # No digit
    valid, err = validate_password_complexity("PasswordDef!")
    assert valid is False
    assert "number" in err

    # No special symbol
    valid, err = validate_password_complexity("Password12345")
    assert valid is False
    assert "special symbol" in err

    # Valid compliant password
    valid, err = validate_password_complexity("Enterprise@Operations2026")
    assert valid is True
    assert err is None


def test_access_token_creation_and_validation():
    """5. Test access token generation, claims, and signature decoding."""
    user_id = 42
    extra = {"email": "ops@enterprise.com", "roles": ["ENGINEER"]}
    token = create_access_token(subject=user_id, extra_claims=extra)

    payload = decode_token(token)
    assert payload["sub"] == "42"
    assert payload["type"] == "access"
    assert payload["email"] == "ops@enterprise.com"
    assert payload["roles"] == ["ENGINEER"]
    assert "exp" in payload
    assert "jti" in payload


def test_expired_token_rejection():
    """6. Test that expired token is rejected with ExpiredSignatureError."""
    user_id = 99
    # Expired 1 hour ago
    expired_token = create_access_token(
        subject=user_id,
        expires_delta=timedelta(seconds=-3600),
    )

    with pytest.raises(jwt.ExpiredSignatureError):
        decode_token(expired_token)


def test_invalid_token_tampering_rejection():
    """7. Test that tampering with the token payload invalidates signature."""
    token = create_access_token(subject=100)
    # Alter token string
    tampered_token = token[:-5] + "XXXXX"

    with pytest.raises(jwt.PyJWTError):
        decode_token(tampered_token)


def test_token_hash_persistence_identifier():
    """Test that SHA-256 token hashing produces consistent deterministic digests."""
    raw_token = "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.sample.token"
    digest1 = hash_token_identifier(raw_token)
    digest2 = hash_token_identifier(raw_token)

    assert digest1 == digest2
    assert len(digest1) == 64
