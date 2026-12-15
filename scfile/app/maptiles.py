from collections.abc import Callable, Iterable
from dataclasses import dataclass
from pathlib import Path

from scfile import exceptions
from scfile.app.game import GameRegion, GameRoot
from scfile.convert import maptiles as convert_maptiles
from scfile.convert.regions import Size
from scfile.options import Options


_IGNORED_MAP_SUFFIXES = ("textures", "sound", "overlay")


@dataclass(frozen=True, slots=True)
class ScanRequest:
    source: str
    game_root: str
    region: str
    fixed_map: str
    selected_map: str
    maps: tuple[str, ...] | None


@dataclass(frozen=True, slots=True)
class ScanResult:
    maps: tuple[str, ...]
    map_name: str | None
    tiles: convert_maptiles.Tiles
    image_size: Size | None


def scan(request: ScanRequest, cancelled: Callable[[], bool]) -> ScanResult:
    """Scan map tile sources and measure the resulting image."""
    if request.game_root:
        maps, map_name, tiles = _scan_game(request, cancelled)
    else:
        maps = ()
        map_name = None
        tiles = _collect((Path(request.source),), cancelled) if request.source else {}

    image_size = None
    if tiles:
        try:
            image_size = convert_maptiles.measure(tiles, Options(), cancelled)

        except exceptions.MergeInterrupted:
            raise

        except (OSError, exceptions.ScFileException):
            pass

    return ScanResult(maps, map_name, tiles, image_size)


def _scan_game(
    request: ScanRequest,
    cancelled: Callable[[], bool],
) -> tuple[tuple[str, ...], str | None, convert_maptiles.Tiles]:
    game = GameRoot(Path(request.game_root))
    region = GameRegion(request.region)

    if request.maps is None:
        return _discover_maps(game, region, request.fixed_map, request.selected_map, cancelled)

    maps = request.maps
    map_name = _select_map(maps, request.fixed_map, request.selected_map)
    if map_name is None:
        return maps, None, {}

    sources = game.asset_paths(Path("pda") / map_name, region)
    return maps, map_name, _collect(sources, cancelled)


def _collect(
    sources: Iterable[Path],
    cancelled: Callable[[], bool],
) -> convert_maptiles.Tiles:
    try:
        return convert_maptiles.collect(sources, cancelled)

    except OSError:
        return {}


def _discover_maps(
    game: GameRoot,
    region: GameRegion,
    fixed_map: str,
    selected_map: str,
    cancelled: Callable[[], bool],
) -> tuple[tuple[str, ...], str | None, convert_maptiles.Tiles]:
    names: set[str] = set()
    for layer in game.asset_layers(region):
        if cancelled():
            raise exceptions.MergeInterrupted()

        try:
            for path in (layer / "pda").iterdir():
                if cancelled():
                    raise exceptions.MergeInterrupted()

                if path.is_dir() and not path.name.lower().endswith(_IGNORED_MAP_SUFFIXES):
                    names.add(path.name)

        except OSError:
            continue

    maps: list[str] = []
    first_tiles: convert_maptiles.Tiles = {}
    preferred = fixed_map or selected_map
    preferred_tiles: convert_maptiles.Tiles = {}

    for name in sorted(names):
        if cancelled():
            raise exceptions.MergeInterrupted()

        tiles = _collect(game.asset_paths(Path("pda") / name, region), cancelled)
        if not tiles:
            continue

        maps.append(name)
        if not first_tiles:
            first_tiles = tiles
        if name == preferred:
            preferred_tiles = tiles

    map_names = tuple(maps)
    map_name = _select_map(map_names, fixed_map, selected_map)
    if map_name is None:
        return map_names, None, {}

    tiles = preferred_tiles if map_name == preferred else first_tiles
    return map_names, map_name, tiles


def _select_map(maps: tuple[str, ...], fixed_map: str, selected_map: str) -> str | None:
    if fixed_map:
        return fixed_map if fixed_map in maps else None

    if selected_map in maps:
        return selected_map

    return maps[0] if maps else None
