"""
Regression tests for the secret commands.

These tests run offline: no Vault, no oidc-agent, no network.
"""
from types import SimpleNamespace

from click.testing import CliRunner

from fedcloudclient.auth import OIDCToken
from fedcloudclient.cli import cli
from fedcloudclient.exception import TokenError
from fedcloudclient.vault_auth import VaultToken


def fake_client(display_name):
    """Minimal stand-in for an hvac client that only answers lookup_self."""
    def lookup():
        return {"data": {"display_name": display_name}}

    return SimpleNamespace(auth=SimpleNamespace(token=SimpleNamespace(lookup_self=lookup)))


def test_get_user_id_decodes_when_payload_is_missing(monkeypatch):
    """get_user_id must return the subject, not None, on the first call."""
    token = OIDCToken()
    token.access_token = "dummy"

    def fake_decode():
        token.payload = {"sub": "abc@egi.eu"}
        token.user_id = "abc@egi.eu"
        return token.payload

    monkeypatch.setattr(token, "decode_token", fake_decode)

    assert token.get_user_id() == "abc@egi.eu"


def test_get_vault_user_id_parses_jwt_display_name(monkeypatch):
    """A token created by jwt login carries <method>-<checkin id>."""
    token = VaultToken()
    monkeypatch.setattr(token, "get_vault_client", lambda: fake_client("jwt-abc@egi.eu"))

    assert token.get_vault_user_id() == "abc@egi.eu"
    assert token.auth_method == "jwt"


def test_get_vault_user_id_keeps_extra_dashes(monkeypatch):
    """Only the first dash separates the method from the user id."""
    token = VaultToken()
    monkeypatch.setattr(token, "get_vault_client", lambda: fake_client("jwt-a-b-c"))

    assert token.get_vault_user_id() == "a-b-c"
    assert token.auth_method == "jwt"


def test_get_vault_user_id_does_not_crash_without_dash(monkeypatch):
    """A display name without a dash must not raise ValueError."""
    token = VaultToken()
    monkeypatch.setattr(token, "get_vault_client", lambda: fake_client("nodash"))

    assert token.get_vault_user_id() == "nodash"


def test_get_missing_secret_reports_clean_error(monkeypatch):
    """A missing path must produce a one line error, not a traceback."""

    def boom(self, command, path, data, vo=None):
        raise TokenError("Error: Server response: InvalidPath: no such path")

    monkeypatch.setattr(VaultToken, "vault_command", boom)

    result = CliRunner().invoke(cli, ["secret", "get", "nope", "--vault-token", "dummy"])

    assert result.exit_code == 1
    assert "No secret found at 'nope'" in result.output
    assert "Traceback" not in result.output


def test_list_missing_path_reports_clean_error(monkeypatch):
    """Same for list, which used to print the stderr object instead of the path."""

    def boom(self, command, path, data, vo=None):
        raise TokenError("Error: Server response: InvalidPath: no such path")

    monkeypatch.setattr(VaultToken, "vault_command", boom)

    result = CliRunner().invoke(cli, ["secret", "list", "nope", "--vault-token", "dummy"])

    assert result.exit_code == 1
    assert "No secrets found at 'nope'" in result.output
    assert "Traceback" not in result.output
