"""The Burp demo script reports the expected outcome for each scenario."""

import pytest
from fastapi.testclient import TestClient

from attacks import run_attacks
from order_mcp_poc import app_secure, app_vulnerable

pytestmark = pytest.mark.security


def by_attack(results):
    return [(r.attack, r.status, r.outcome.split(":")[0]) for r in results]


def test_script_against_vulnerable(settings):
    with TestClient(app_vulnerable.create_app(settings)) as client:
        results = run_attacks.run("vulnerable", "http://testserver", client, settings)
    assert by_attack(results) == [("A1", 401, "HTTP 401"), ("A2", 200, "DATA"), ("A2", 200, "DATA")]
    assert '"owner": "bob"' in results[1].outcome


def test_script_against_secure(settings):
    with TestClient(app_secure.create_app(settings)) as client:
        results = run_attacks.run("secure", "http://testserver", client, settings)
    assert by_attack(results) == [
        ("A1", 401, "HTTP 401"),
        ("A2", 401, "HTTP 401"),
        ("A3", 200, "tool error"),
        ("A3", 200, "tool error"),
        ("A4", 401, "HTTP 401"),
        ("A4", 401, "HTTP 401"),
        ("A4", 401, "HTTP 401"),
        ("OK", 200, "DATA"),
    ]
    assert '"owner": "alice"' in results[-1].outcome


def test_main_refuses_non_loopback_target():
    with pytest.raises(SystemExit):
        run_attacks.main(["--target", "vulnerable", "--base-url", "http://example.com"])
