from pathlib import Path

import pytest

from scfile import exceptions
from scfile.convert import paths
from scfile.enums import OnConflict
from scfile.options import Options


def test_source(tmp_path: Path) -> None:
    file = tmp_path / "source.bin"
    directory = tmp_path / "directory"
    file.write_bytes(b"")
    directory.mkdir()

    assert paths.source(file) == file

    for path in (directory, tmp_path / "missing.bin"):
        with pytest.raises(exceptions.FileNotFound):
            paths.source(path)


def test_destination(tmp_path: Path) -> None:
    source = tmp_path / "source.bin"
    directory = tmp_path / "output"
    file = directory / "renamed.png"

    assert paths.destination(source, directory, ".png") == directory / "source.png"
    assert not directory.exists()

    assert paths.destination(source, file, ".png") == file

    missing_file = tmp_path / "missing.png"
    assert paths.destination(source, missing_file, ".png") == missing_file

    suffixed_directory = tmp_path / "output.png"
    suffixed_directory.mkdir()
    assert paths.destination(source, suffixed_directory, ".png") == (suffixed_directory / "source.png")


def test_output(tmp_path: Path) -> None:
    source = tmp_path / "source.bin"
    output = tmp_path / "output.png"
    output.write_bytes(b"existing")

    assert paths.output(source, output, ".png", Options()) == output
    assert paths.output(source, output, ".png", Options(on_conflict=OnConflict.SKIP)) is None
    assert paths.output(source, output, ".png", Options(on_conflict=OnConflict.RENAME)) == tmp_path / "output (1).png"


def test_unique(tmp_path: Path) -> None:
    path = tmp_path / "output.png"
    path.write_bytes(b"")
    (tmp_path / "output (1).png").write_bytes(b"")

    assert paths.unique(path) == tmp_path / "output (2).png"


def test_stage_creates_parent_on_publish(tmp_path: Path) -> None:
    output = tmp_path / "nested" / "deeper" / "output.png"

    with paths.stage(output) as temporary:
        assert temporary.parent == tmp_path
        assert not output.parent.exists()
        temporary.write_bytes(b"complete")

    assert output.read_bytes() == b"complete"


def test_stage_failure_does_not_create_parent(tmp_path: Path) -> None:
    output = tmp_path / "nested" / "deeper" / "output.png"

    with pytest.raises(ValueError), paths.stage(output) as temporary:
        temporary.write_bytes(b"unfinished")
        raise ValueError

    assert not output.parent.exists()
    assert not (tmp_path / "nested").exists()
    assert not tuple(tmp_path.glob(".output.png.*.tmp"))


def test_stage_failure_preserves_existing_output(tmp_path: Path) -> None:
    output = tmp_path / "output.png"
    output.write_bytes(b"original")

    with pytest.raises(ValueError), paths.stage(output) as temporary:
        temporary.write_bytes(b"unfinished")
        raise ValueError

    assert output.read_bytes() == b"original"


def test_stage_collision_and_cleanup(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    output = tmp_path / "output.png"
    collision = tmp_path / f".{output.name}.{'00' * 6}.tmp"
    collision.write_bytes(b"existing")
    names = iter((bytes(6), bytes([1]) * 6))
    monkeypatch.setattr(paths.os, "urandom", lambda _: next(names))

    with pytest.raises(ValueError), paths.stage(output) as temporary:
        temporary.write_bytes(b"unfinished")
        raise ValueError

    assert collision.read_bytes() == b"existing"
    assert not temporary.exists()
    assert not output.exists()
