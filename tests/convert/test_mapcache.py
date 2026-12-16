from pathlib import Path
from tests.fixtures import ASSETS

import pytest

from scfile import exceptions
from scfile.convert.mapcache import Region, group, merge, scan
from scfile.options import Options


def test_group() -> None:
    paths = [
        Path("r.0.0.mdat"),
        Path("reg.1.-1.mdat"),
        Path("invalid.mdat"),
    ]

    assert group(paths) == {
        (1, -1): [Path("reg.1.-1.mdat")],
    }


def test_scan(tmp_path: Path) -> None:
    (tmp_path / "r.0.0.mdat").write_bytes(b"data")
    (tmp_path / "empty.mdat").write_bytes(b"")
    (tmp_path / "cached.bck.mdat").write_bytes(b"data")
    nested = tmp_path / "nested"
    nested.mkdir()
    (nested / "r.1.0.mdat").write_bytes(b"data")

    result = scan(tmp_path)

    assert {path.name for path in result.paths} == {"r.0.0.mdat", "r.1.0.mdat"}
    assert not result.errors


def test_scan_file(tmp_path: Path) -> None:
    source = tmp_path / "reg.0.0.mdat"
    source.write_bytes(b"data")

    result = scan(source)

    assert result.paths == [source]
    assert not result.errors


def test_scan_cancel(tmp_path: Path) -> None:
    (tmp_path / "r.0.0.mdat").write_bytes(b"data")

    result = scan(tmp_path, lambda: True)

    assert not result.paths
    assert not result.errors


def test_merge_cancel(tmp_path: Path) -> None:
    with pytest.raises(exceptions.MergeInterrupted):
        merge(Region(0, 0), [tmp_path / "r.0.0.mdat"], tmp_path, Options(), lambda: True)


def test_merge_cancel_before_publish(tmp_path: Path, monkeypatch) -> None:
    class Encoder:
        prefix = "r."

        def __init__(self, content, options, *, output, resources) -> None:
            self.output = output

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def encode(self) -> None:
            self.output.write_bytes(b"partial")

        @staticmethod
        def suffix() -> str:
            return ".mca"

    monkeypatch.setattr("scfile.convert.mapcache.formats.McaEncoder", Encoder)
    target = tmp_path / "r.0.0.mca"
    target.write_bytes(b"previous")
    checks = 0

    def cancelled() -> bool:
        nonlocal checks
        checks += 1
        return checks == 2

    with pytest.raises(exceptions.MergeInterrupted):
        merge(Region(0, 0), [], tmp_path, Options(mca_backup=False), cancelled)

    assert target.read_bytes() == b"previous"
    assert not list(tmp_path.glob(".*.tmp"))


def test_merge_backup(tmp_path: Path) -> None:
    source = ASSETS / "formats/region/source/r.0.0.mdat"
    target = tmp_path / "r.0.0.mca"
    target.write_bytes(b"previous")

    result = merge(Region(0, 0), [source, source], tmp_path, Options(mdat_version=5))

    assert result.filename == target.name
    assert result.chunks > 0
    assert target.exists()
    assert target.with_suffix(".mca.bck").read_bytes() == b"previous"


def test_merge_backup_copy_failure(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    target = tmp_path / "r.0.0.mca"
    backup = target.with_suffix(".mca.bck")
    target.write_bytes(b"previous")

    def fail_copy(_source: Path, destination: Path) -> None:
        destination.write_bytes(b"partial")
        raise OSError("copy failed")

    monkeypatch.setattr("scfile.convert.mapcache.shutil.copy2", fail_copy)

    with pytest.raises(OSError, match="copy failed"):
        merge(Region(0, 0), [], tmp_path, Options())

    assert target.read_bytes() == b"previous"
    assert not backup.exists()
    assert not list(tmp_path.glob(".*.tmp"))


def test_merge_backup_preserves_original_when_mca_publish_fails(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    target = tmp_path / "r.0.0.mca"
    backup = target.with_suffix(".mca.bck")
    target.write_bytes(b"previous")
    replace = Path.replace

    def fail_target_replace(self: Path, destination: Path) -> Path:
        if destination == target:
            raise OSError("publish failed")
        return replace(self, destination)

    monkeypatch.setattr(Path, "replace", fail_target_replace)

    with pytest.raises(OSError, match="publish failed"):
        merge(Region(0, 0), [], tmp_path, Options())

    assert target.read_bytes() == b"previous"
    assert backup.read_bytes() == b"previous"
    assert not list(tmp_path.glob(".*.tmp"))


def test_merge_without_backup(tmp_path: Path) -> None:
    source = ASSETS / "formats/region/source/r.0.0.mdat"
    target = tmp_path / "r.0.0.mca"
    target.write_bytes(b"previous")

    merge(Region(0, 0), [source], tmp_path, Options(mca_backup=False, mdat_version=5))

    assert target.exists()
    assert not target.with_suffix(".mca.bck").exists()


def test_merge_keeps_first_backup(tmp_path: Path) -> None:
    source = ASSETS / "formats/region/source/r.0.0.mdat"
    target = tmp_path / "r.0.0.mca"
    backup = target.with_suffix(".mca.bck")
    target.write_bytes(b"later")
    backup.write_bytes(b"original")

    merge(Region(0, 0), [source], tmp_path, Options(mdat_version=5))

    assert backup.read_bytes() == b"original"
