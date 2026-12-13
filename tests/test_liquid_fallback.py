"""Liquid d1.2: forced provider + the free-tier fallback route.

The fallback matters because the zen free tier is an unannounced-quota relay:
when it 429s, the choice is which paid model answers instead. Liquid d1.2 is
$0.02 per 1M input tokens against paid jev's $0.042 for the same answer shape,
so it is tried first — and paid jev stays the route when no LIQUID_API_KEY
exists, which is the pre-existing behaviour.
"""
from __future__ import annotations

import email.message
import importlib.util
import json
import urllib.error
from pathlib import Path

import pytest

SERVER = Path(__file__).resolve().parents[1] / "mcp" / "jev" / "server.py"

_CLEARED = (
    "TYPESAFE_API_KEY",
    "LIQUID_API_KEY",
    "JEV_API_KEY",
    "OPENCODE_ZEN_API_KEY",
    "OPENCODE_API_KEY",
    "JEV_PROVIDER",
    "JEV_MODEL",
    "JEV_ENDPOINT",
    "JEV_REQUIRE_TYPESAFE",
    "JEV_FALLBACK_TO_PAID",
    "JEV_FALLBACK_MODEL",
    "JEV_FALLBACK_LIQUID_MODEL",
    "HERMES_HOME",
    "HERMES_PROFILE",
    "JEV_PROFILE",
    "JEV_MCP",
    "PLUGIN_ROOT",
    "PLUGIN_DATA",
    "CLAUDE_PLUGIN_ROOT",
)


@pytest.fixture()
def srv(monkeypatch, tmp_path):
    for name in _CLEARED:
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("JEV_API_KEY_FILE", str(tmp_path / "api_key"))
    spec = importlib.util.spec_from_file_location("jev_server_liquid_under_test", SERVER)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class _Resp:
    def __init__(self, payload, status=200):
        self._payload = json.dumps(payload).encode()
        self.status = status

    def read(self):
        return self._payload

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False


def _fake_transport(calls, *, fail_first_with=429):
    """Record each Request; fail the first one the way the relay does."""

    def fake(req, timeout=60, attempts=3):
        calls.append(req)
        if len(calls) == 1:
            raise urllib.error.HTTPError(
                req.full_url, fail_first_with, "quota", email.message.Message(), None
            )
        return _Resp(
            {
                "model": json.loads(req.data)["model"],
                "answers": {"q": {"type": "noul", "noul": 0.7}},
                "usage": {"input_tokens": 120, "output_tokens": 0},
            }
        )

    return fake


def _ask(srv):
    return srv._systemone_post("state text", {"q": {"type": "noul"}}, _retry_paid=True)


def test_provider_detection(srv):
    assert srv._provider_for(srv._LIQUID_ENDPOINT) == "liquid"
    assert srv._provider_for(srv._TYPESAFE_ENDPOINT) == "typesafe"
    assert srv._provider_for(srv._DEFAULT_ENDPOINT) == "opencode"


def test_forced_liquid_target_ignores_stale_zen_model(srv, monkeypatch):
    monkeypatch.setenv("JEV_PROVIDER", "liquid")
    monkeypatch.setenv("JEV_MODEL", "jev-1.13-free")
    monkeypatch.setenv("LIQUID_API_KEY", "liquid-key")
    endpoint, model, key = srv._resolve_jev_target()
    assert endpoint == srv._LIQUID_ENDPOINT
    assert model == srv._DEFAULT_LIQUID_MODEL == "d1.2"
    assert key == "liquid-key"


def test_forced_liquid_without_key_names_the_variable(srv, monkeypatch):
    monkeypatch.setenv("JEV_PROVIDER", "liquid")
    with pytest.raises(RuntimeError, match="LIQUID_API_KEY"):
        _ask(srv)


def test_fallback_prefers_typesafe_when_both_keys_exist(srv, monkeypatch):
    """Keep the calibrated jev model first until Liquid has a real A/B run."""
    monkeypatch.setenv("OPENCODE_ZEN_API_KEY", "zen-key")
    monkeypatch.setenv("TYPESAFE_API_KEY", "typesafe-key")
    monkeypatch.setenv("LIQUID_API_KEY", "liquid-key")
    monkeypatch.setenv("JEV_PROVIDER", "opencode")
    calls: list = []
    monkeypatch.setattr(srv, "_urlopen_retry", _fake_transport(calls))

    assert _ask(srv)["q"]["noul"] == 0.7

    assert calls[0].full_url == srv._DEFAULT_ENDPOINT
    assert calls[1].full_url == srv._TYPESAFE_ENDPOINT
    assert json.loads(calls[1].data)["model"] == srv._DEFAULT_TYPESAFE_MODEL
    assert calls[1].get_header("Authorization") == "Bearer typesafe-key"


def test_fallback_uses_liquid_when_typesafe_key_absent(srv, monkeypatch):
    monkeypatch.setenv("OPENCODE_ZEN_API_KEY", "zen-key")
    monkeypatch.setenv("LIQUID_API_KEY", "liquid-key")
    calls: list = []
    monkeypatch.setattr(srv, "_urlopen_retry", _fake_transport(calls))

    assert _ask(srv)["q"]["noul"] == 0.7

    assert len(calls) == 2
    assert calls[0].full_url == srv._DEFAULT_ENDPOINT      # free relay first
    assert calls[1].full_url == srv._LIQUID_ENDPOINT       # then Liquid
    assert json.loads(calls[1].data)["model"] == "d1.2"
    assert calls[1].get_header("Authorization") == "Bearer liquid-key"
    assert srv._USAGE["billable"] is True


def test_fallback_stays_on_paid_jev_without_liquid_key(srv, monkeypatch):
    monkeypatch.setenv("OPENCODE_ZEN_API_KEY", "zen-key")
    calls: list = []
    monkeypatch.setattr(srv, "_urlopen_retry", _fake_transport(calls))

    assert _ask(srv)["q"]["noul"] == 0.7

    assert [c.full_url for c in calls] == [srv._DEFAULT_ENDPOINT] * 2
    assert json.loads(calls[1].data)["model"] == "jev-1.13"
    assert calls[1].get_header("Authorization") == "Bearer zen-key"


def test_fallback_uses_typesafe_before_opencode_paid(srv, monkeypatch):
    """OpenCode Models credits can be empty while the TypeSafe account is funded."""
    monkeypatch.setenv("OPENCODE_ZEN_API_KEY", "zen-key")
    monkeypatch.setenv("TYPESAFE_API_KEY", "typesafe-key")
    monkeypatch.setenv("JEV_PROVIDER", "opencode")  # free primary, funded TS backup
    calls: list = []
    monkeypatch.setattr(srv, "_urlopen_retry", _fake_transport(calls))

    assert _ask(srv)["q"]["noul"] == 0.7

    assert calls[0].full_url == srv._DEFAULT_ENDPOINT
    assert calls[1].full_url == srv._TYPESAFE_ENDPOINT
    assert json.loads(calls[1].data)["model"] == srv._DEFAULT_TYPESAFE_MODEL
    assert calls[1].get_header("Authorization") == "Bearer typesafe-key"


def test_fallback_model_is_overridable(srv, monkeypatch):
    monkeypatch.setenv("OPENCODE_ZEN_API_KEY", "zen-key")
    monkeypatch.setenv("LIQUID_API_KEY", "liquid-key")
    monkeypatch.setenv("JEV_FALLBACK_LIQUID_MODEL", "d1.2-ultra")
    calls: list = []
    monkeypatch.setattr(srv, "_urlopen_retry", _fake_transport(calls))

    _ask(srv)
    assert json.loads(calls[1].data)["model"] == "d1.2-ultra"


def test_opt_out_keeps_the_original_error(srv, monkeypatch):
    monkeypatch.setenv("OPENCODE_ZEN_API_KEY", "zen-key")
    monkeypatch.setenv("LIQUID_API_KEY", "liquid-key")
    monkeypatch.setenv("JEV_FALLBACK_TO_PAID", "0")
    calls: list = []
    monkeypatch.setattr(srv, "_urlopen_retry", _fake_transport(calls))

    with pytest.raises(RuntimeError, match="HTTP 429"):
        _ask(srv)
    assert len(calls) == 1


def test_jgrep_is_skipped_on_liquid(srv, monkeypatch):
    monkeypatch.setenv("JEV_PROVIDER", "liquid")
    monkeypatch.setattr(srv.shutil, "which", lambda _name: "/usr/bin/jgrep")
    assert srv._jgrep_bin() is None


def test_one_global_env_file_serves_every_profile(srv, monkeypatch, tmp_path):
    """`~/.hermes/.env` is read before any profile file: no per-profile copies."""
    home = tmp_path / "hermes"
    home.mkdir()
    (home / ".env").write_text("LIQUID_API_KEY=global-liquid\n")
    monkeypatch.setenv("HERMES_HOME", str(home))
    monkeypatch.setenv("HERMES_PROFILE", "a-profile-with-no-env-at-all")
    assert srv._liquid_key() == "global-liquid"
