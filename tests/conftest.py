"""Shared fixtures. No external dependencies: settings are built in memory."""

import pytest

from order_mcp_poc.auth import JwtCodec
from order_mcp_poc.config import Settings

TEST_SECRET = "test-secret-0123456789-abcdefghijklmnopqrstuvwxyz"


@pytest.fixture
def settings() -> Settings:
    return Settings(
        jwt_secret=TEST_SECRET,
        jwt_issuer="order-mcp-poc",
        jwt_audience="order-mcp-poc-api",
        jwt_ttl_seconds=300,
        _env_file=None,
    )


@pytest.fixture
def codec(settings) -> JwtCodec:
    return JwtCodec(settings)


@pytest.fixture
def alice_token(codec) -> str:
    return codec.issue("alice")


@pytest.fixture
def bob_token(codec) -> str:
    return codec.issue("bob")
