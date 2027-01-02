"""Settings in vidx.service, from specs/003-restart-and-recovery.md. systemd itself is not tested."""

import configparser
from pathlib import Path

import pytest

# Automatic restarts wait for LOP-37, see LOP-30 in docs/open-points.md.
not_implemented = pytest.mark.xfail(strict=True, raises=AssertionError, reason="LOP-30")


@pytest.fixture
def unit():
    parser = configparser.ConfigParser(interpolation=None)
    parser.optionxform = str  # systemd distinguishes upper and lower case
    parser.read(Path(__file__).parents[1] / "vidx.service")
    return parser


@not_implemented
@pytest.mark.req("REQ-SRV-01")
def test_service_restarts_after_an_error_without_limit(unit):
    assert unit.get("Service", "Restart", fallback=None) == "on-failure"
    assert unit.get("Service", "RestartSec", fallback=None) in ("5", "5s")
    assert unit.get("Unit", "StartLimitIntervalSec", fallback=None) == "0"


@not_implemented
@pytest.mark.req("REQ-SRV-02")
def test_service_does_not_restart_after_invalid_arguments(unit):
    assert unit.get("Service", "RestartPreventExitStatus", fallback=None) == "2"
