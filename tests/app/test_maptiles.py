from collections.abc import Callable, Iterable
from pathlib import Path

import pytest

from scfile import exceptions
from scfile.app import maptiles
from scfile.convert import maptiles as convert_maptiles
from scfile.convert.regions import Region, Size


def test_scan_source(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    source = tmp_path / "map"
    source.mkdir()
    tiles = {Region(0, 0): source / "r.0.0.ol"}
    collected: list[Path] = []

    def collect(
        sources: Iterable[Path], cancelled: Callable[[], bool]
    ) -> convert_maptiles.Tiles:
        collected.extend(sources)
        return tiles

    def measure(*args: object) -> Size:
        return Size(256, 256)

    monkeypatch.setattr(convert_maptiles, "collect", collect)
    monkeypatch.setattr(convert_maptiles, "measure", measure)

    result = maptiles.scan(
        maptiles.ScanRequest(str(source), "", "", "", "", None),
        lambda: False,
    )

    assert collected == [source]
    assert result.maps == ()
    assert result.map_name is None
    assert result.tiles == tiles
    assert result.image_size == Size(256, 256)


def test_scan_without_source() -> None:
    result = maptiles.scan(
        maptiles.ScanRequest("", "", "", "", "", None),
        lambda: False,
    )

    assert result == maptiles.ScanResult((), None, {}, None)


def test_scan_game_uses_selected_map(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    pda = tmp_path / "modassets/assets/pda"
    (pda / "map").mkdir(parents=True)
    (pda / "map_ru").mkdir()
    tiles = {Region(0, 0): pda / "map_ru/r.0.0.ol"}
    collected: list[Path] = []

    def collect(
        sources: Iterable[Path], cancelled: Callable[[], bool]
    ) -> convert_maptiles.Tiles:
        collected.extend(sources)
        return tiles

    monkeypatch.setattr(convert_maptiles, "collect", collect)
    monkeypatch.setattr(convert_maptiles, "measure", lambda *args: Size(256, 256))

    result = maptiles.scan(
        maptiles.ScanRequest(
            "source",
            str(tmp_path),
            "ru",
            "",
            "map_ru",
            ("map", "map_ru"),
        ),
        lambda: False,
    )

    assert collected == [pda / "map_ru"]
    assert result.maps == ("map", "map_ru")
    assert result.map_name == "map_ru"
    assert result.tiles == tiles


def test_discover_maps_filters_directories_and_keeps_selection(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    pda = tmp_path / "modassets/assets/pda"
    for name in ("map", "map_ru", "sound", "textures", "map_overlay"):
        (pda / name).mkdir(parents=True)

    def collect(
        sources: Iterable[Path], cancelled: Callable[[], bool]
    ) -> convert_maptiles.Tiles:
        return {Region(0, 0): next(iter(sources)) / "r.0.0.ol"}

    monkeypatch.setattr(convert_maptiles, "collect", collect)
    monkeypatch.setattr(convert_maptiles, "measure", lambda *args: Size(256, 256))

    result = maptiles.scan(
        maptiles.ScanRequest("source", str(tmp_path), "ru", "", "map_ru", None),
        lambda: False,
    )

    assert result.maps == ("map", "map_ru")
    assert result.map_name == "map_ru"
    assert result.tiles == {Region(0, 0): pda / "map_ru/r.0.0.ol"}


def test_scan_propagates_interruption_from_measure(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    source = tmp_path / "map"
    source.mkdir()
    monkeypatch.setattr(
        convert_maptiles,
        "collect",
        lambda *args: {Region(0, 0): source / "r.0.0.ol"},
    )

    def interrupt(*args: object) -> Size:
        raise exceptions.MergeInterrupted()

    monkeypatch.setattr(convert_maptiles, "measure", interrupt)

    with pytest.raises(exceptions.MergeInterrupted):
        maptiles.scan(
            maptiles.ScanRequest(str(source), "", "", "", "", None),
            lambda: False,
        )


def test_discover_maps_stops_when_cancelled(tmp_path: Path) -> None:
    (tmp_path / "modassets/assets").mkdir(parents=True)

    with pytest.raises(exceptions.MergeInterrupted):
        maptiles.scan(
            maptiles.ScanRequest("source", str(tmp_path), "ru", "", "", None),
            lambda: True,
        )


def test_scan_treats_collect_oserror_as_no_tiles(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    source = tmp_path / "map"
    source.mkdir()

    def fail(*args: object) -> convert_maptiles.Tiles:
        raise OSError("cannot read map")

    monkeypatch.setattr(convert_maptiles, "collect", fail)

    result = maptiles.scan(
        maptiles.ScanRequest(str(source), "", "", "", "", None),
        lambda: False,
    )

    assert result == maptiles.ScanResult((), None, {}, None)
