import traceback
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from PySide6.QtCore import QObject, Signal, Slot

from scfile import exceptions
from scfile.app.events import TaskError
from scfile.app.game import GameRegion, GameRoot
from scfile.app.gui import threads
from scfile.convert import maptiles
from scfile.convert.regions import Size
from scfile.options import Options


IGNORED_MAP_SUFFIXES = ("textures", "sound", "overlay")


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
    tiles: maptiles.Tiles
    image_size: Size | None


class Scanner(QObject):
    scanned = Signal(int, object)
    failed = Signal(int, object)

    def __init__(self, requests: threads.RequestTokens) -> None:
        super().__init__()
        self.requests = requests

    @Slot(int, object)
    def scan(self, request: int, data: ScanRequest) -> None:
        if not self.requests.matches(request):
            return

        def cancelled() -> bool:
            return not self.requests.matches(request)

        try:
            result = self._scan(data, cancelled)
        except exceptions.MergeInterrupted:
            return
        except Exception as error:
            if not cancelled():
                self.failed.emit(
                    request,
                    TaskError(error, source=data.source or None, traceback=traceback.format_exc()),
                )
            return

        if not cancelled():
            self.scanned.emit(request, result)

    @staticmethod
    def _scan(request: ScanRequest, cancelled: Callable[[], bool]) -> ScanResult:
        if request.game_root:
            game = GameRoot(Path(request.game_root))
            region = GameRegion(request.region)
            if request.maps is None:
                maps, map_name, tiles = _discover_maps(game, region, request.fixed_map, request.selected_map, cancelled)
            else:
                maps = request.maps
                map_name = _select_map(maps, request.fixed_map, request.selected_map)
                sources = game.asset_paths(Path("pda") / map_name, region) if map_name else ()
                try:
                    tiles = maptiles.collect(sources, cancelled)
                except OSError:
                    tiles = {}
        else:
            maps = ()
            map_name = None
            try:
                tiles = maptiles.collect((Path(request.source),), cancelled) if request.source else {}
            except OSError:
                tiles = {}

        image_size = None
        if tiles:
            try:
                image_size = maptiles.measure(tiles, Options(), cancelled)
            except exceptions.MergeInterrupted:
                raise
            except (OSError, exceptions.ScFileException):
                pass

        return ScanResult(maps, map_name, tiles, image_size)


class MapTilesScanner(QObject):
    changed = Signal()
    failed = Signal(object)
    requested = Signal(int, object)

    def __init__(self, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self.maps: tuple[str, ...] = ()
        self.map_name: str | None = None
        self.tiles: maptiles.Tiles = {}
        self.image_size: Size | None = None
        self.busy = False

        self._requests = threads.RequestTokens()
        self._scanner = Scanner(self._requests)
        self.requested.connect(self._scanner.scan)
        self._scanner.scanned.connect(self._scanned)
        self._scanner.failed.connect(self._failed)
        self._thread = threads.worker(self, self._scanner)
        self._thread.start()

    def refresh(
        self,
        source: str,
        game_root: str,
        region: str,
        fixed_map: str,
        selected_map: str,
        maps: tuple[str, ...] | None,
    ) -> None:
        request = self._requests.next()
        if not source:
            self._set((), None, {}, None, False)
            return

        self._set(
            self.maps if maps is None else maps,
            self.map_name if maps is None else selected_map,
            self.tiles,
            self.image_size,
            True,
        )
        self.requested.emit(
            request,
            ScanRequest(source, game_root, region, fixed_map, selected_map, maps),
        )

    @Slot(int, object)
    def _scanned(self, request: int, result: ScanResult) -> None:
        if self._requests.matches(request):
            self._set(result.maps, result.map_name, result.tiles, result.image_size, False)

    @Slot(int, object)
    def _failed(self, request: int, error: object) -> None:
        if self._requests.matches(request):
            self._set((), None, {}, None, False)
            self.failed.emit(error)

    def _set(
        self,
        maps: tuple[str, ...],
        map_name: str | None,
        tiles: maptiles.Tiles,
        image_size: Size | None,
        busy: bool,
    ) -> None:
        self.maps = maps
        self.map_name = map_name
        self.tiles = tiles
        self.image_size = image_size
        self.busy = busy
        self.changed.emit()

    def stop(self) -> None:
        self._requests.next()
        threads.stop(self._thread)


def _discover_maps(
    game: GameRoot,
    region: GameRegion,
    fixed_map: str,
    selected_map: str,
    cancelled: Callable[[], bool],
) -> tuple[tuple[str, ...], str | None, maptiles.Tiles]:
    names: set[str] = set()
    for layer in game.asset_layers(region):
        if cancelled():
            raise exceptions.MergeInterrupted()

        try:
            for path in (layer / "pda").iterdir():
                if cancelled():
                    raise exceptions.MergeInterrupted()
                if path.is_dir() and not path.name.lower().endswith(IGNORED_MAP_SUFFIXES):
                    names.add(path.name)
        except OSError:
            continue

    maps = []
    first_tiles: maptiles.Tiles = {}
    preferred = fixed_map or selected_map
    preferred_tiles: maptiles.Tiles = {}
    for name in sorted(names):
        if cancelled():
            raise exceptions.MergeInterrupted()
        try:
            tiles = maptiles.collect(game.asset_paths(Path("pda") / name, region), cancelled)
        except OSError:
            continue
        if not tiles:
            continue

        maps.append(name)
        if not first_tiles:
            first_tiles = tiles
        if name == preferred:
            preferred_tiles = tiles

    if fixed_map:
        map_name = fixed_map if fixed_map in maps else None
    else:
        map_name = selected_map if selected_map in maps else (maps[0] if maps else None)

    if map_name is None:
        return tuple(maps), None, {}
    tiles = preferred_tiles if map_name == preferred else first_tiles
    return tuple(maps), map_name, tiles


def _select_map(maps: tuple[str, ...], fixed_map: str, selected_map: str) -> str | None:
    if fixed_map:
        return fixed_map if fixed_map in maps else None
    if selected_map in maps:
        return selected_map
    return maps[0] if maps else None
