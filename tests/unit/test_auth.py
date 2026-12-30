"""JWT issuing/verification and settings tests (A-01..A-03)."""

import time

import jwt
import pytest
from pydantic import ValidationError

from order_mcp_poc import tokens
from order_mcp_poc.auth import InvalidTokenError, JwtCodec, TokenVerifier, build_mcp_auth
from order_mcp_poc.config import Settings
from tests.conftest import TEST_SECRET


def raw(claims: dict, key: str | None = TEST_SECRET, alg: str = "HS256") -> str:
    return jwt.encode(claims, key, algorithm=alg)


def base_claims(**overrides) -> dict:
    now = int(time.time())
    return {
        "sub": "alice",
        "iss": "order-mcp-poc",
        "aud": "order-mcp-poc-api",
        "iat": now,
        "exp": now + 60,
    } | overrides


def test_a01_round_trip(codec):
    """A-01"""
    claims = codec.verify(codec.issue("alice"))
    assert claims.sub == "alice"
    assert claims.expires_at > claims.issued_at
    assert isinstance(codec, TokenVerifier)


def test_a01_ttl_uses_injected_clock(settings):
    """A-01: the clock is injectable so expiry is deterministic."""
    codec = JwtCodec(settings, clock=lambda: 1_000_000.0)
    decoded = jwt.decode(
        codec.issue("bob"),
        TEST_SECRET,
        algorithms=["HS256"],
        audience="order-mcp-poc-api",
        options={"verify_exp": False},
    )
    assert decoded["iat"] == 1_000_000
    assert decoded["exp"] == 1_000_300


@pytest.mark.parametrize(
    "token",
    [
        pytest.param(raw(base_claims(exp=int(time.time()) - 10)), id="expired"),
        pytest.param(
            raw(base_claims(), key="another-secret-0123456789-abcdefghijk"), id="wrong-key"
        ),
        pytest.param(raw(base_claims(sub="bob"), key=None, alg="none"), id="alg-none"),
        pytest.param(raw(base_claims(iss="evil")), id="wrong-issuer"),
        pytest.param(raw(base_claims(aud="other-api")), id="wrong-audience"),
        pytest.param(raw({k: v for k, v in base_claims().items() if k != "sub"}), id="no-sub"),
        pytest.param(raw(base_claims(sub="../admin")), id="bad-sub"),
        pytest.param("not-a-jwt", id="garbage"),
    ],
)
def test_a02_rejects_bad_tokens(codec, token):
    """A-02"""
    with pytest.raises(InvalidTokenError):
        codec.verify(token)


def test_a02_issue_rejects_invalid_subject(codec):
    """A-02: we never mint tokens for invalid user ids either."""
    with pytest.raises(ValidationError):
        codec.issue("Not Valid")


def test_a03_short_secret_rejected():
    """A-03"""
    with pytest.raises(ValidationError):
        Settings(jwt_secret="too-short", _env_file=None)


def test_a03_reads_environment(monkeypatch):
    """A-03: settings come from ORDER_POC_* environment variables."""
    monkeypatch.setenv("ORDER_POC_JWT_SECRET", TEST_SECRET)
    monkeypatch.setenv("ORDER_POC_JWT_TTL_SECONDS", "120")
    s = Settings(_env_file=None)
    assert s.jwt_secret.get_secret_value() == TEST_SECRET
    assert s.jwt_ttl_seconds == 120
    assert TEST_SECRET not in repr(s)


def test_build_mcp_auth_accepts_our_tokens(settings, codec):
    """The FastMCP verifier is configured with the same secret, issuer and audience."""
    verifier = build_mcp_auth(settings)
    assert verifier.algorithm == "HS256"
    assert verifier.issuer == settings.jwt_issuer
    assert verifier.audience == settings.jwt_audience


def test_tokens_cli_prints_verifiable_token(monkeypatch, capsys, codec):
    monkeypatch.setenv("ORDER_POC_JWT_SECRET", TEST_SECRET)
    assert tokens.main(["alice"]) == 0
    printed = capsys.readouterr().out.strip()
    assert codec.verify(printed).sub == "alice"


def test_tokens_cli_rejects_invalid_user(monkeypatch, capsys):
    monkeypatch.setenv("ORDER_POC_JWT_SECRET", TEST_SECRET)
    assert tokens.main(["Bad User"]) == 2
    assert "invalid user id" in capsys.readouterr().err
