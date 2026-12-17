from collections.abc import Callable
from pathlib import Path
from shutil import copyfile
from typing import Any

from tests.fixtures import ASSETS

import pytest
from click.testing import CliRunner

from scfile.app.cli import scfile
from scfile.app.cli.cmd import animate as animate_module
from scfile.app.cli.cmd import convert as convert_module
from scfile.app.cli.cmd import mapcache as mapcache_module
from scfile.app.cli.cmd import maptiles as maptiles_module
from scfile.app.enums import OutputLayout, TaskKind
from scfile.app.tasks.convert import OutputDirectory, OutputTarget
from scfile.content import ModelContent
from scfile.convert.regions import Region
from scfile.enums import FileFormat, OnConflict


MAP_TILE = ASSETS / "formats/textures/source/texture_rgba.ol"


def test_convert_options(
    tmp_path: Path,
    command_runner: Callable[[Any, TaskKind, bool], list[Any]],
) -> None:
    source = tmp_path / "source"
    source.mkdir()
    output = tmp_path / "output"
    tasks = command_runner(convert_module, TaskKind.CONVERT, False)

    result = CliRunner().invoke(
        scfile,
        [
            "convert",
            str(source),
            "-O",
            str(output),
            "-I",
            "mic",
            "-F",
            "glb",
            "--skeleton",
            "--animation",
            "--on-conflict",
            "rename",
            "-W",
            "3",
            "--verbose",
        ],
    )

    assert result.exit_code == 0
    task = tasks[0]
    assert task.sources == (source,)
    assert task.output == OutputDirectory(output)
    assert task.layout is OutputLayout.ROOTED
    assert task.workers == 3
    assert task.filters == (FileFormat.MIC.suffix,)
    assert task.options.output_formats[ModelContent] is FileFormat.GLB
    assert task.options.skeleton
    assert task.options.animation
    assert task.options.on_conflict is OnConflict.RENAME


def test_convert_single_file_uses_output_target(
    tmp_path: Path,
    command_runner: Callable[[Any, TaskKind, bool], list[Any]],
) -> None:
    source = tmp_path / "source.mic"
    source.touch()
    output = tmp_path / "result.png"
    tasks = command_runner(convert_module, TaskKind.CONVERT, False)

    result = CliRunner().invoke(scfile, ["convert", str(source), "-O", str(output)])

    assert result.exit_code == 0
    assert tasks[0].output == OutputTarget(output)


def test_convert_default_formats(
    tmp_path: Path,
    command_runner: Callable[[Any, TaskKind, bool], list[Any]],
) -> None:
    source = tmp_path / "source"
    source.mkdir()
    tasks = command_runner(convert_module, TaskKind.CONVERT, False)

    result = CliRunner().invoke(scfile, ["convert", str(source)])

    assert result.exit_code == 0
    assert ".mcsb" in tasks[0].filters
    assert ".mdat" not in tasks[0].filters


def test_convert_mdat_filter_is_not_available(tmp_path: Path) -> None:
    source = tmp_path / "source"
    source.mkdir()

    result = CliRunner().invoke(scfile, ["convert", str(source), "-I", "mdat"])

    assert result.exit_code == 2
    assert "Invalid value for '-I'" in result.output


@pytest.mark.parametrize("layout", OutputLayout)
def test_convert_layout(tmp_path: Path, layout: OutputLayout) -> None:
    source = tmp_path / "source"
    source.mkdir()

    result = CliRunner().invoke(scfile, ["convert", str(source), "--layout", layout.value])

    assert result.exit_code == 0


def test_convert_failure(
    tmp_path: Path,
    command_runner: Callable[[Any, TaskKind, bool], list[Any]],
) -> None:
    source = tmp_path / "source"
    source.mkdir()
    command_runner(convert_module, TaskKind.CONVERT, True)

    result = CliRunner().invoke(scfile, ["convert", str(source)])

    assert result.exit_code == 1


def test_convert_features(
    tmp_path: Path,
    command_runner: Callable[[Any, TaskKind, bool], list[Any]],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    source = tmp_path / "source"
    source.mkdir()
    command_runner(convert_module, TaskKind.CONVERT, False)
    warnings: list[str] = []
    monkeypatch.setattr(convert_module, "warn", warnings.append)

    result = CliRunner().invoke(scfile, ["convert", str(source), "-F", "obj", "--skeleton"])

    assert result.exit_code == 0
    assert len(warnings) == 1


def test_arms_options(
    tmp_path: Path,
    command_runner: Callable[[Any, TaskKind, bool], list[Any]],
) -> None:
    animation = tmp_path / "animation.mcvd"
    model = tmp_path / "model.mcsb"
    hands = tmp_path / "hands.mcsb"
    for path in (animation, model, hands):
        path.touch()
    tasks = command_runner(animate_module, TaskKind.ANIMATE, False)

    result = CliRunner().invoke(
        scfile,
        ["animate", "arms", str(animation), str(model), str(hands), "-O", str(tmp_path)],
    )

    assert result.exit_code == 0
    task = tasks[0]
    assert task.operation is animate_module.convert.animate.arms
    assert task.source == animation
    assert task.models == (model, hands)
    assert task.output == tmp_path / "animation.glb"


def test_face_and_body_options(
    tmp_path: Path,
    command_runner: Callable[[Any, TaskKind, bool], list[Any]],
) -> None:
    source = tmp_path / "source"
    model = tmp_path / "model"
    source.touch()
    model.touch()
    tasks = command_runner(animate_module, TaskKind.ANIMATE, False)
    runner = CliRunner()

    face = runner.invoke(scfile, ["animate", "face", str(source), str(model), "-O", str(tmp_path)])
    body = runner.invoke(scfile, ["animate", "body", str(source), str(model), "-O", str(tmp_path), "--raw"])

    assert face.exit_code == 0
    assert body.exit_code == 0
    assert tasks[0].operation is animate_module.convert.animate.face
    assert tasks[1].operation is animate_module.convert.animate.body
    assert tasks[1].options.mcal_extended


def test_animate_failure(
    tmp_path: Path,
    command_runner: Callable[[Any, TaskKind, bool], list[Any]],
) -> None:
    source = tmp_path / "source"
    model = tmp_path / "model"
    source.touch()
    model.touch()
    command_runner(animate_module, TaskKind.ANIMATE, True)

    result = CliRunner().invoke(scfile, ["animate", "body", str(source), str(model)])

    assert result.exit_code == 1


def test_mapcache(
    tmp_path: Path,
    command_runner: Callable[[Any, TaskKind, bool], list[Any]],
) -> None:
    source = tmp_path / "cache"
    source.mkdir()
    fragment = tmp_path / "reg.0.0.mdat"
    fragment.touch()
    output = tmp_path / "regions"
    tasks = command_runner(mapcache_module, TaskKind.MAPCACHE, False)
    result = CliRunner().invoke(
        scfile,
        [
            "mapcache",
            str(source),
            str(fragment),
            "-O",
            str(output),
            "-W",
            "3",
            "--no-biomes",
            "--no-tiles",
            "--no-backup",
            "--verbose",
        ],
    )

    assert result.exit_code == 0
    task = tasks[0]
    assert task.sources == (source, fragment)
    assert task.output == output
    assert task.workers == 3
    assert not task.options.mdat_biomes
    assert not task.options.mdat_materials
    assert not task.options.mca_backup


@pytest.mark.parametrize("name", ["reg.0.0.mdat", "cache"])
def test_mapcache_single_source(tmp_path: Path, name: str) -> None:
    cache = tmp_path / "map_cache" / "5.0"
    cache.mkdir(parents=True)
    source = cache / name
    fragment = source
    if name == "cache":
        source.mkdir()
        fragment = source / "reg.0.0.mdat"
    copyfile(ASSETS / "formats/region/source/r.0.0.mdat", fragment)

    result = CliRunner().invoke(scfile, ["mapcache", str(source)])

    assert result.exit_code == 0, result.output
    output = cache if source.is_file() else cache / f"{name}_mca"
    assert (output / "r.0.0.mca").is_file()


def test_mapcache_requires_output_for_multiple_sources(tmp_path: Path) -> None:
    result = CliRunner().invoke(scfile, ["mapcache", str(tmp_path), str(tmp_path)])

    assert result.exit_code == 2
    assert "--output is required" in result.output


def test_maptiles_game_region(
    tmp_path: Path,
    command_runner: Callable[[Any, TaskKind, bool], list[Any]],
) -> None:
    game = tmp_path / "game"
    base = game / "modassets/assets/pda/map"
    localized = game / "modassets/assets/_localized/ru/pda/map_bar_save"
    patch = game / "bin_ru/patchassets/assets/pda/map"
    for folder in (base, localized, patch):
        folder.mkdir(parents=True)
        copyfile(MAP_TILE, folder / "r.0.0.ol")

    output = tmp_path / "map.jpg"
    tasks = command_runner(maptiles_module, TaskKind.MAPTILES, False)

    result = CliRunner().invoke(
        scfile,
        ["maptiles", str(game), "map", str(output), "--region", "ru"],
    )

    assert result.exit_code == 0
    assert tasks[0].tiles == {Region(0, 0): patch / "r.0.0.ol"}

    result = CliRunner().invoke(
        scfile,
        ["maptiles", str(game), "map_bar_save", str(output), "--region", "ru"],
    )

    assert result.exit_code == 0
    assert tasks[1].tiles == {Region(0, 0): localized / "r.0.0.ol"}

    result = CliRunner().invoke(
        scfile,
        ["maptiles", str(game), "map", str(output), "--region", "missing"],
    )

    assert result.exit_code != 0


def test_mapcache_failure(
    tmp_path: Path,
    command_runner: Callable[[Any, TaskKind, bool], list[Any]],
) -> None:
    source = tmp_path / "cache"
    source.mkdir()
    command_runner(mapcache_module, TaskKind.MAPCACHE, True)
    result = CliRunner().invoke(scfile, ["mapcache", str(source)])

    assert result.exit_code == 1


@pytest.mark.parametrize(
    ("name", "options", "save"),
    (
        ("map.jpg", (), {"format": "JPEG", "quality": 92}),
        ("map.png", (), {"format": "PNG", "compress_level": 6}),
        ("map.png", ("--png-compression", "9"), {"format": "PNG", "compress_level": 9}),
        ("map.jpeg", ("--jpeg-quality", "95"), {"format": "JPEG", "quality": 95}),
    ),
)
def test_maptiles_options(
    tmp_path: Path,
    command_runner: Callable[[Any, TaskKind, bool], list[Any]],
    name: str,
    options: tuple[str, ...],
    save: dict[str, int | str],
) -> None:
    source = tmp_path / "tiles"
    source.mkdir()
    tile = source / "r.0.0.ol"
    copyfile(MAP_TILE, tile)
    output = tmp_path / name
    tasks = command_runner(maptiles_module, TaskKind.MAPTILES, False)

    result = CliRunner().invoke(scfile, ["maptiles", str(source), str(output), *options])

    assert result.exit_code == 0
    task = tasks[0]
    assert task.tiles == {Region(0, 0): tile}
    assert task.output == output
    assert task.save == save
    assert task.scale == 100


def test_maptiles_scale(
    tmp_path: Path,
    command_runner: Callable[[Any, TaskKind, bool], list[Any]],
) -> None:
    source = tmp_path / "tiles"
    source.mkdir()
    copyfile(MAP_TILE, source / "r.0.0.ol")
    tasks = command_runner(maptiles_module, TaskKind.MAPTILES, False)

    result = CliRunner().invoke(
        scfile,
        ["maptiles", str(source), str(tmp_path / "map.jpg"), "--scale", "50"],
    )

    assert result.exit_code == 0
    assert tasks[0].scale == 50


@pytest.mark.parametrize(
    ("name", "options"),
    (
        ("map.jpg", ("--png-compression", "6")),
        ("map.png", ("--jpeg-quality", "92")),
        ("map.webp", ()),
        ("map.jpg", ("--scale", "0")),
        ("map.jpg", ("--scale", "101")),
    ),
)
def test_maptiles_validation(
    tmp_path: Path,
    command_runner: Callable[[Any, TaskKind, bool], list[Any]],
    name: str,
    options: tuple[str, ...],
) -> None:
    source = tmp_path / "tiles"
    source.mkdir()
    copyfile(MAP_TILE, source / "r.0.0.ol")
    tasks = command_runner(maptiles_module, TaskKind.MAPTILES, False)
    result = CliRunner().invoke(scfile, ["maptiles", str(source), str(tmp_path / name), *options])

    assert result.exit_code != 0
    assert not tasks


def test_maptiles_empty(
    tmp_path: Path,
    command_runner: Callable[[Any, TaskKind, bool], list[Any]],
) -> None:
    source = tmp_path / "tiles"
    source.mkdir()
    tasks = command_runner(maptiles_module, TaskKind.MAPTILES, False)

    result = CliRunner().invoke(scfile, ["maptiles", str(source), str(tmp_path / "map.jpg")])

    assert result.exit_code != 0
    assert not tasks


def test_maptiles_failure(
    tmp_path: Path,
    command_runner: Callable[[Any, TaskKind, bool], list[Any]],
) -> None:
    source = tmp_path / "tiles"
    source.mkdir()
    copyfile(MAP_TILE, source / "r.0.0.ol")
    command_runner(maptiles_module, TaskKind.MAPTILES, True)

    result = CliRunner().invoke(scfile, ["maptiles", str(source), str(tmp_path / "map.jpg")])

    assert result.exit_code == 1


@pytest.mark.parametrize("verbose", (False, True))
def test_convert_nonstandalone(verbose: bool, tmp_path: Path) -> None:
    source = ASSETS / "formats/models/source/library.mcal"
    output = tmp_path / "output"
    args = ["convert", str(source), "-O", str(output), "-W", "1"]
    if verbose:
        args.append("--verbose")

    result = CliRunner().invoke(scfile, args)

    assert result.exit_code == 0
    assert not list(output.glob("**/*"))
