import pytest

from tools.shell_test import build_command, validate_command


def test_allowed_test_command_uses_network_none():
    cmd = build_command("pytest -q", "/tmp/work")
    assert "--network" in cmd and "none" in cmd


def test_shell_test_rejects_arbitrary_command():
    with pytest.raises(ValueError):
        validate_command("curl https://example.com")
