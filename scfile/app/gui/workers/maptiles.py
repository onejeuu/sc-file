import traceback

from PySide6.QtCore import QObject, Signal, Slot

from scfile import exceptions
from scfile.app import maptiles
from scfile.app.events import TaskError
from scfile.app.gui import threads
from scfile.convert.maptiles import Tiles
from scfile.convert.regions import Size


class Scanner(QObject):
    scanned = Signal(int, object)
    failed = Signal(int, object)

    def __init__(self, requests: threads.RequestTokens) -> None:
        super().__init__()
        self.requests = requests

    @Slot(int, object)
    def scan(self, request: int, data: maptiles.ScanRequest) -> None:
        if not self.requests.matches(request):
            return

        def cancelled() -> bool:
            return not self.requests.matches(request)

        try:
            result = maptiles.scan(data, cancelled)

        except exceptions.MergeInterrupted:
            return

        except Exception as error:
            if not cancelled():
                self.failed.emit(
                    request,
                    TaskError(
                        error,
                        source=data.source or None,
                        traceback=traceback.format_exc(),
                    ),
                )
            return

        if not cancelled():
            self.scanned.emit(request, result)


class MapTilesScanner(QObject):
    changed = Signal()
    failed = Signal(object)
    requested = Signal(int, object)

    def __init__(self, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self.maps: tuple[str, ...] = ()
        self.map_name: str | None = None
        self.tiles: Tiles = {}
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
            maptiles.ScanRequest(source, game_root, region, fixed_map, selected_map, maps),
        )

    @Slot(int, object)
    def _scanned(self, request: int, result: maptiles.ScanResult) -> None:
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
        tiles: Tiles,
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
