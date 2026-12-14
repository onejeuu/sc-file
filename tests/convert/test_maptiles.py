from pathlib import Path
from shutil import copyfile

import pytest
from PIL import Image

from scfile import exceptions
from scfile.convert import maptiles
from scfile.enums import OnConflict
from scfile.options import Options
from tests.fixtures import ASSETS


SOURCE = ASSETS / "formats/textures/source/texture_rgba.ol"


def _tile(folder: Path, x: int, z: int) -> Path:
    path = folder / f"r.{x}.{z}.ol"
    copyfile(SOURCE, path)
    return path


def test_scan(tmp_path: Path) -> None:
    expected = _tile(tmp_path, -1, 2)
    (tmp_path / "r.0.0.ol").write_bytes(b"garbage")
    copyfile(SOURCE, tmp_path / "texture.ol")

    assert maptiles.scan(tmp_path) == {maptiles.Region(-1, 2): expected}


def test_collect(tmp_path: Path) -> None:
    base = tmp_path / "base"
    patch = tmp_path / "patch"
    base.mkdir()
    patch.mkdir()

    original = _tile(base, 0, 0)
    unchanged = _tile(base, 1, 0)
    replacement = _tile(patch, 0, 0)
    (patch / "r.1.0.ol").write_bytes(b"garbage")

    assert maptiles.collect((base, patch)) == {
        maptiles.Region(0, 0): replacement,
        maptiles.Region(1, 0): unchanged,
    }
    assert original != replacement


def test_assemble(tmp_path: Path) -> None:
    _tile(tmp_path, -1, 1)
    _tile(tmp_path, 0, 1)
    output = tmp_path / "output/map.jpg"

    result = maptiles.assemble(tmp_path, output)

    assert result == maptiles.AssembleResult(output, 2)
    with Image.open(output) as image:
        assert image.format == "JPEG"
        assert image.mode == "RGB"
        assert image.size == (1344, 504)


def test_assemble_scale(tmp_path: Path) -> None:
    _tile(tmp_path, 0, 0)
    _tile(tmp_path, 1, 0)
    output = tmp_path / "output/map.png"

    maptiles.assemble(tmp_path, output, save={"format": "PNG"}, scale=50)

    with Image.open(output) as image:
        assert image.size == (672, 252)


@pytest.mark.parametrize(
    ("size", "scale", "expected"),
    (
        (maptiles.Size(1024, 1024), 100, maptiles.Size(1024, 1024)),
        (maptiles.Size(1024, 1024), 50, maptiles.Size(512, 512)),
        (maptiles.Size(5, 3), 50, maptiles.Size(3, 2)),
        (maptiles.Size(1, 1), 1, maptiles.Size(1, 1)),
    ),
)
def test_scale_size(size: maptiles.Size, scale: int, expected: maptiles.Size) -> None:
    assert maptiles.scale_size(size, scale) == expected


def test_measure(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    first = _tile(tmp_path, 0, 0)
    second = _tile(tmp_path, 1, 1)
    tiles = maptiles.scan(tmp_path)
    monkeypatch.setattr(maptiles, "_size", lambda *args: maptiles.Size(4, 3))
    monkeypatch.setattr(maptiles, "_decode", lambda *args: pytest.fail("decoded tile pixels"))

    assert tiles == {maptiles.Region(0, 0): first, maptiles.Region(1, 1): second}
    assert maptiles.measure(tiles) == maptiles.Size(8, 6)


def test_progress(tmp_path: Path) -> None:
    paths = [_tile(tmp_path, 0, 0), _tile(tmp_path, 1, 0)]
    completed: list[Path | None] = []

    maptiles.assemble(
        tmp_path,
        tmp_path / "map.jpg",
        progress=completed.append,
        encoding=lambda: completed.append(None),
    )

    assert completed == [*paths, None]


def test_empty(tmp_path: Path) -> None:
    with pytest.raises(exceptions.ConversionError):
        maptiles.assemble(tmp_path, tmp_path / "map.jpg")


@pytest.mark.parametrize(
    ("name", "save", "expected"),
    (
        ("map.png", {"format": "PNG", "compress_level": 1}, "PNG"),
        ("map.data", {"format": "BMP"}, "BMP"),
    ),
)
def test_formats(tmp_path: Path, name: str, save: maptiles.SaveOptions, expected: str) -> None:
    _tile(tmp_path, 0, 0)
    output = tmp_path / name

    maptiles.assemble(tmp_path, output, save=save)

    with Image.open(output) as image:
        assert image.format == expected


def test_skip_preserves_existing_output(tmp_path: Path) -> None:
    _tile(tmp_path, 0, 0)
    output = tmp_path / "map.jpg"
    output.write_bytes(b"previous")

    result = maptiles.assemble(tmp_path, output, Options(on_conflict=OnConflict.SKIP))

    assert result.output is None
    assert result.tiles == 0
    assert output.read_bytes() == b"previous"


def test_rename_writes_a_new_output(tmp_path: Path) -> None:
    _tile(tmp_path, 0, 0)
    output = tmp_path / "map.jpg"
    output.write_bytes(b"previous")

    result = maptiles.assemble(tmp_path, output, Options(on_conflict=OnConflict.RENAME))

    assert result.output == tmp_path / "map (1).jpg"
    assert result.output is not None
    assert result.tiles == 1
    assert output.read_bytes() == b"previous"
    assert result.output.read_bytes() != b"previous"


@pytest.mark.parametrize(("scale", "expected"), ((100, (4, 2)), (50, (2, 1))))
def test_tile_size(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    scale: int,
    expected: tuple[int, int],
) -> None:
    _tile(tmp_path, 0, 0)
    _tile(tmp_path, 1, 0)
    sizes = [maptiles.Size(2, 2), maptiles.Size(4, 4)]
    images = [Image.new("RGB", (size.width, size.height)) for size in sizes]
    monkeypatch.setattr(maptiles, "_size", lambda *args: sizes.pop(0))
    monkeypatch.setattr(maptiles, "_decode", lambda *args: images.pop(0))

    output = tmp_path / "map.png"
    maptiles.assemble(tmp_path, output, save={"format": "PNG"}, scale=scale)

    with Image.open(output) as image:
        assert image.size == expected


def test_aspect(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    first = _tile(tmp_path, 0, 0)
    second = _tile(tmp_path, 1, 0)
    sizes = {
        first: maptiles.Size(2, 2),
        second: maptiles.Size(4, 2),
    }
    monkeypatch.setattr(maptiles, "_size", lambda path, options, resources: sizes[path])

    with pytest.raises(exceptions.ConversionError):
        maptiles.assemble(tmp_path, tmp_path / "map.jpg")


def test_cancelled(tmp_path: Path) -> None:
    _tile(tmp_path, 0, 0)

    with pytest.raises(exceptions.MergeInterrupted):
        maptiles.assemble(tmp_path, tmp_path / "map.jpg", cancelled=lambda: True)


def test_invalid_scale(tmp_path: Path) -> None:
    with pytest.raises(exceptions.ConversionError):
        maptiles.render({}, tmp_path / "map.jpg", scale=0)
