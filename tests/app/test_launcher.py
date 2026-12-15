import io
import sys

import click
import pytest

from scfile.app import launcher


def test_gui(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(sys, "argv", ["scfile"])
    monkeypatch.setattr(launcher, "run_gui", lambda: 7)

    with pytest.raises(SystemExit) as raised:
        launcher.main()

    assert raised.value.code == 7


def test_cli(monkeypatch: pytest.MonkeyPatch) -> None:
    received: list[list[str]] = []
    monkeypatch.setattr(sys, "argv", ["scfile", "--help"])
    monkeypatch.setattr(launcher, "run_cli", lambda args: received.append(args) or 0)

    with pytest.raises(SystemExit) as raised:
        launcher.main()

    assert raised.value.code == 0
    assert received == [["--help"]]


def test_streams_prepared(monkeypatch: pytest.MonkeyPatch) -> None:
    with (
        io.TextIOWrapper(io.BytesIO(), encoding="cp1251") as stdout,
        io.TextIOWrapper(io.BytesIO(), encoding="cp1251") as stderr,
        monkeypatch.context() as m,
    ):
        m.setattr(sys, "stdout", stdout)
        m.setattr(sys, "stderr", stderr)
        m.setattr(sys, "argv", ["scfile", "--help"])
        m.setattr(launcher, "run_cli", lambda _: 0)

        with pytest.raises(SystemExit):
            launcher.main()

        for stream in (stdout, stderr):
            stream.write("✓")
            stream.flush()
            assert stream.buffer.getvalue() == "✓".encode("utf-8")


@pytest.mark.parametrize("error", [click.UsageError("bad"), click.Abort()])
def test_error(monkeypatch: pytest.MonkeyPatch, error: Exception) -> None:
    monkeypatch.setattr(sys, "argv", ["scfile", "convert"])
    monkeypatch.setattr(launcher, "run_cli", lambda _: (_ for _ in ()).throw(error))
    monkeypatch.setattr(launcher.console, "invalid", lambda _: None)
    monkeypatch.setattr(launcher.console, "aborted", lambda _: None)

    with pytest.raises(SystemExit) as raised:
        launcher.main()

    expected = error.exit_code if isinstance(error, click.ClickException) else 130
    assert raised.value.code == expected
