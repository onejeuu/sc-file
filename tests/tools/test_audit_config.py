from types import SimpleNamespace

import pytest
from click.testing import CliRunner

from tools.cmd.audit import command, config, relations


def test_audit_selects_all_formats_and_relations(monkeypatch, tmp_path) -> None:
    def run_audit(settings, console):
        assert settings.formats == config.FORMATS
        assert settings.relations == relations.NAMES
        return SimpleNamespace(run=lambda: 0)

    monkeypatch.setattr(config, "read", lambda: {})
    monkeypatch.setattr(command, "Audit", run_audit)

    result = CliRunner().invoke(command.audit, [str(tmp_path), "-F", "all", "-R", "all"])

    assert result.exit_code == 0, result.exception


def test_read_missing_config_is_empty(monkeypatch, tmp_path) -> None:
    monkeypatch.setattr(config, "CONFIG", tmp_path / "missing.toml")

    assert config.read() == {}


def test_resolve_cli_values_override_config(monkeypatch, tmp_path) -> None:
    monkeypatch.setattr(config, "read", lambda: {"path": "config-root", "workers": 8, "animation": False})

    result = config.resolve(tmp_path, ("nbt",), (), 1, True, True, None)

    assert result.root == tmp_path.resolve()
    assert result.formats == ("nbt",)
    assert result.workers == 1
    assert result.animation is True
    assert result.mdat_extended is True


def test_resolve_rejects_negative_config_workers(monkeypatch, tmp_path) -> None:
    monkeypatch.setattr(config, "read", lambda: {"workers": -1})

    with pytest.raises(config.click.UsageError, match="workers"):
        config.resolve(tmp_path, (), (), None, None, None)
