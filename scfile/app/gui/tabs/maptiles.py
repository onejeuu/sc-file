from pathlib import Path

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QHBoxLayout, QLabel, QSlider, QSpinBox, QVBoxLayout, QWidget

from scfile.app.events import TaskItem, TaskItemFailure, TaskProgress, TaskStarted, TaskSummary
from scfile.app.game import GameRegion, GameRoot
from scfile.app.gui import strings
from scfile.app.gui.settings import Settings
from scfile.app.gui.styles import MAX_FORM_WIDTH, Styles
from scfile.app.gui.tasks import TaskManager
from scfile.app.gui.widgets.card import CardWidget
from scfile.app.gui.widgets.combo import ComboBox
from scfile.app.gui.widgets.disabled import DisabledCursor
from scfile.app.gui.widgets.path import PathField
from scfile.app.gui.widgets.progress import ProgressButton
from scfile.app.gui.widgets.tiles import MapTilesEncodingWidget
from scfile.app.gui.widgets.warnings import WarningsWidget
from scfile.app.gui.workers.maptiles import MapTilesScanner
from scfile.app.tasks.maptiles import MapTilesImage, MapTilesTask
from scfile.convert import maptiles
from scfile.convert.regions import Bounds, Size
from scfile.options import Options


REGION_NAMES = {"ru": "Russian", "en": "English", "es": "Spanish", "fr": "French", "ko": "Korean"}
PNG_WARNING_COMPRESSION = 7
PNG_WARNING_TILES = 20


class MapTilesTab(QWidget):
    error = Signal(object)

    def __init__(self, tasks: TaskManager, settings: Settings):
        super().__init__()
        self.tasks = tasks
        self.settings = settings
        self.source_touched = False
        self.output_touched = False
        self._scan_output = ""
        self.running = False
        self.game: GameRoot | None = None
        self.tiles: maptiles.Tiles = {}
        self.image_size: Size | None = None
        scanner = self.scanner = MapTilesScanner(self)
        self.destroyed.connect(lambda: scanner.stop())
        self._build_ui()

        self.scanner.changed.connect(self._scan_changed)
        self.scanner.failed.connect(self.error.emit)
        self.tasks.busy_changed.connect(self._sync)
        self.tasks.reported.connect(self._report)
        self.tasks.completed.connect(self._complete)
        self.apply_game_root()
        self._sync()

    def _build_ui(self) -> None:
        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 16, 16, 0)
        layout.setSpacing(16)

        title = QLabel(strings.get("title.maptiles"))
        title.setStyleSheet(Styles.TITLE)
        layout.addWidget(title)

        self.source = PathField(
            strings.get("label.maptiles.source"),
            placeholder="pda/map",
            caption=strings.get("dialog.maptiles.source"),
            label_suffix=".ol",
        )
        self.source.changed.connect(self._edit_source)
        self.source.reset_requested.connect(self._restore_default_source)
        self.source.text_changed.connect(self._source_changed)

        self.region_label = QLabel(strings.get("label.maptiles.region"))
        self.region_label.setStyleSheet(Styles.LABEL)
        self.region = ComboBox()
        self.region.view().setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.region.setPlaceholderText(strings.get("placeholder.maptiles.region"))
        self.region.activated.connect(self._region_changed)

        self.map_label = QLabel(strings.get("label.maptiles.map"))
        self.map_label.setStyleSheet(Styles.LABEL)
        self.map = ComboBox()
        self.map.view().setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.map.setPlaceholderText(strings.get("placeholder.maptiles.map"))
        self.map.activated.connect(self._map_changed)

        self.encoding = MapTilesEncodingWidget()
        self.encoding.changed.connect(self._format_changed)
        self.encoding.value_changed.connect(self._sync)
        self.scale_label = QLabel(strings.get("label.maptiles.scale"))
        self.scale = QSlider(Qt.Orientation.Horizontal)
        self.scale.setStyleSheet(Styles.SLIDER)
        self.scale.setCursor(Qt.CursorShape.PointingHandCursor)
        self.scale.setRange(1, 100)
        self.scale.setValue(100)
        self.scale_value = QSpinBox()
        self.scale_value.setStyleSheet(Styles.SPIN)
        self.scale_value.setFixedWidth(74)
        self.scale_value.setRange(1, 100)
        self.scale_value.setValue(100)
        self.scale_value.setSuffix("%")
        self.scale.valueChanged.connect(self.scale_value.setValue)
        self.scale_value.valueChanged.connect(self.scale.setValue)
        self.scale_value.valueChanged.connect(self._scale_changed)
        self.output = PathField(
            strings.get("label.maptiles.output"),
            placeholder=strings.get("placeholder.path"),
            caption=strings.get("dialog.maptiles.output"),
            mode="save",
            file_filter="Images (*.jpg *.jpeg *.png)",
            default_suffix=self.encoding.format.suffix,
        )
        self.output.changed.connect(self._edit_output)
        self.output.reset_requested.connect(self._restore_default_output)

        source_card = CardWidget(strings.get("label.form.source"))
        source_card.content.addWidget(self.source)

        selectors = QHBoxLayout()
        selectors.setContentsMargins(0, 0, 0, 0)
        selectors.setSpacing(10)
        for label, select in ((self.map_label, self.map), (self.region_label, self.region)):
            field = QWidget()
            field_layout = QVBoxLayout(field)
            field_layout.setContentsMargins(0, 0, 0, 0)
            field_layout.setSpacing(4)
            field_layout.addWidget(label)
            field_layout.addWidget(select)
            selectors.addWidget(field, 1)
        source_card.content.addLayout(selectors)
        source_card.setMaximumWidth(MAX_FORM_WIDTH)
        layout.addWidget(source_card)

        self.resolution = QLabel()
        self.resolution.setStyleSheet(Styles.SECONDARY)
        self.resolution.setMinimumHeight(self.resolution.fontMetrics().height())
        self.estimate = QLabel()
        self.estimate.setStyleSheet(Styles.SECONDARY)
        self.estimate.setMinimumHeight(self.estimate.fontMetrics().height())
        result_card = CardWidget(strings.get("label.form.output"))
        result_card.content.addWidget(self.output)
        result_card.content.addWidget(self.encoding)
        scale_layout = QHBoxLayout()
        scale_layout.setContentsMargins(0, 0, 0, 0)
        scale_layout.setSpacing(10)
        scale_layout.addWidget(self.scale_label)
        scale_layout.addWidget(self.scale, 1)
        scale_layout.addWidget(self.scale_value)
        result_card.content.addLayout(scale_layout)
        result_card.content.addWidget(self.resolution)
        result_card.content.addWidget(self.estimate)
        result_card.setMaximumWidth(MAX_FORM_WIDTH)
        layout.addWidget(result_card)
        self.region_cursor = DisabledCursor(self.region)
        self.region_cursor.set(False, strings.get("tooltip.maptiles.region"))
        self.map_cursor = DisabledCursor(self.map)
        self.map_cursor.set(False, strings.get("tooltip.maptiles.map"))

        layout.addStretch()

        self.warnings = WarningsWidget()
        self.warnings.setMaximumWidth(MAX_FORM_WIDTH)
        layout.addWidget(self.warnings)

        self.submit = ProgressButton(strings.get("button.maptiles"))
        self.submit.setFixedHeight(54)
        self.submit.setStyleSheet(Styles.BUTTON_ACCENT)
        self.submit.setCursor(Qt.CursorShape.PointingHandCursor)
        self.submit.clicked.connect(self._start_merge)
        layout.addWidget(self.submit)
        self.submit_cursor = DisabledCursor(self.submit)

    def apply_export_path(self, path: Path) -> None:
        self.settings.export_path = path
        self._source_changed(self.source.value)

    def apply_game_root(self) -> None:
        if not self.source.value.strip() and self.settings.resolve_paths and self.settings.game_root is not None:
            self.source.value = self.settings.game_root.as_posix()
        else:
            self._source_changed(self.source.value)

    def _restore_default_source(self) -> None:
        if self.settings.resolve_paths and self.settings.game_root is not None:
            self.source_touched = False
            self.source.value = self.settings.game_root.as_posix()
            self._source_changed(self.source.value)

    def apply_path_resolution(self) -> None:
        self._source_changed(self.source.value)

    def _suggested_output(self) -> Path | None:
        if not self.settings.resolve_paths or self._source_invalid():
            return None

        name = self._source_name()
        return self.settings.export_path / f"{name}{self.encoding.format.suffix}" if name else None

    def _source_changed(self, _: str) -> None:
        value = self.source.value.strip()
        source = Path(value) if value else None

        if source is not None:
            resolved = self._resolve_source(source)
            if resolved != source:
                self.source.value = resolved.as_posix()
                return

        self._update_game(source)
        self._refresh(discover_maps=True)

    def _region_changed(self, _: int) -> None:
        self._refresh(discover_maps=True)

    def _map_changed(self, _: int) -> None:
        self._refresh()

    def _resolve_source(self, source: Path) -> Path:
        if not self.settings.resolve_paths or not source.is_dir():
            return source

        source = source.resolve()
        game = GameRoot.find(source)
        if game is None:
            return source

        pda = (game.assets / "pda").resolve()
        return source if source.is_relative_to(pda) else pda

    def _update_game(self, source: Path | None) -> None:
        if source is None:
            self._clear_game()
            return

        source = source.resolve()
        game = GameRoot.find(source)
        if game is None:
            self._clear_game()
            return

        pda = (game.assets / "pda").resolve()
        if source == pda:
            self._load_game(game)
            return

        if source.parent == pda:
            self._load_game(game)
            return

        self._clear_game()

    def _update_output(self) -> None:
        if self.settings.resolve_paths:
            suggested = self._suggested_output()
            self.output.value = suggested.as_posix() if suggested else ""

    def _restore_default_output(self) -> None:
        if output := self._suggested_output():
            self.output.value = output.as_posix()
            self._sync()

    def _load_game(self, game: GameRoot) -> None:
        self.game = game
        self._load_regions()

    def _load_regions(self) -> None:
        if self.game is None:
            return

        regions = self.game.regions
        current = self.region.currentData()
        preferred = GameRegion(strings.LANG.lower())
        selected = current if current in regions else preferred
        if selected not in regions:
            selected = regions[0] if regions else None

        # Keep the default localization first in the dropdown.
        regions = tuple(region for region in regions if region == preferred) + tuple(
            region for region in regions if region != preferred
        )

        self.region.clear()
        for region in regions:
            self.region.add_named_item(region, REGION_NAMES.get(region))
        self.region.setCurrentIndex(regions.index(selected) if selected else -1)

        enabled = bool(regions)
        self.region_label.setEnabled(enabled)
        self.region_cursor.set(enabled, strings.get("tooltip.maptiles.region"))

    def _set_maps(self, names: tuple[str, ...], selected: str | None) -> None:
        fixed = self._fixed_map()
        if fixed is not None and fixed not in names:
            self._clear_maps("tooltip.maptiles.empty.map")
            return

        current = fixed or selected
        if self._available_maps() != names:
            self.map.clear()
            for name in names:
                title = strings.get(f"maptiles.map.{name}", name)
                self.map.add_named_item(name, title if title != name else None)

        if not names:
            self._disable_maps("tooltip.maptiles.empty.map")
            return

        enabled = fixed is None
        self.map_label.setEnabled(enabled)
        tooltip = "tooltip.maptiles.map" if enabled else "tooltip.maptiles.fixed.map"
        self.map_cursor.set(enabled, strings.get(tooltip))
        index = names.index(current) if current in names else 0
        if self.map.currentIndex() != index:
            self.map.setCurrentIndex(index)

    def _clear_game(self) -> None:
        self.game = None
        self.region.clear()
        self.region_label.setEnabled(False)
        self.region_cursor.set(False, strings.get("tooltip.maptiles.region"))
        self._clear_maps()

    def _clear_maps(self, tooltip: str = "tooltip.maptiles.map") -> None:
        self.map.clear()
        self._disable_maps(tooltip)

    def _disable_maps(self, tooltip: str) -> None:
        self.map_label.setEnabled(False)
        self.map_cursor.set(False, strings.get(tooltip))

    def _region(self) -> GameRegion:
        value = self.region.currentData()
        return GameRegion(value) if isinstance(value, str) else GameRegion(strings.LANG.lower())

    def _fixed_map(self) -> str | None:
        value = self.source.value.strip()
        if not value or self.game is None:
            return None

        source = Path(value).resolve()
        pda = (self.game.assets / "pda").resolve()
        return source.name if source.parent == pda else None

    def _edit_source(self, value: str) -> None:
        self.source_touched = True
        self._source_changed(value)

    def _edit_output(self, _: str) -> None:
        self.output_touched = True
        if image_format := MapTilesImage.parse(Path(self.output.value.strip())):
            self._set_format(image_format)
        self._sync()

    def _format_changed(self, image_format: MapTilesImage) -> None:
        self.output.default_suffix = image_format.suffix
        if value := self.output.value.strip():
            self.output.value = Path(value).with_suffix(image_format.suffix).as_posix()
            self.output_touched = True
        self._sync()

    def _scale_changed(self, _: int) -> None:
        self._sync()

    def _set_format(self, image_format: MapTilesImage) -> None:
        self.encoding.format = image_format
        self.output.default_suffix = image_format.suffix

    def _source_name(self) -> str | None:
        if self.game is not None:
            return self._map_name()

        value = self.source.value.strip()
        return Path(value).name if value else None

    def _map_name(self) -> str | None:
        value = self.map.currentData()
        return value if isinstance(value, str) else None

    def _source_invalid(self) -> bool:
        return not self.tiles

    def _output_invalid(self) -> bool:
        value = self.output.value.strip()
        output = Path(value)
        return not value or output.is_dir() or MapTilesImage.parse(output) is None

    def _submit_error(self) -> str | None:
        errors = (
            "tooltip.task.busy" if self.tasks.busy and not self.running else None,
            "tooltip.form.invalid" if self.scanner.busy or self._source_invalid() or self._output_invalid() else None,
        )
        return next((error for error in errors if error), None)

    def _sync(self) -> None:
        suggested = self._suggested_output()
        self.output.initial_path = (suggested or self.settings.export_path).as_posix()

        source_invalid = self.source_touched and not self.scanner.busy and self._source_invalid()
        source_error = strings.get("tooltip.maptiles.invalid.source") if source_invalid else None
        self.source.set_error(source_error)

        output_invalid = self.output_touched and self._output_invalid()
        output_error = strings.get("tooltip.maptiles.invalid.output") if output_invalid else None
        self.output.set_error(output_error)

        output = Path(self.output.value.strip())
        warnings = (strings.get("warning.maptiles.overwrite"),) if output.is_file() else ()
        scale_area = self.scale.value() ** 2 / 10_000
        if self.encoding.format is MapTilesImage.PNG and (
            len(self.tiles) * scale_area > PNG_WARNING_TILES
            or self.encoding.png_compression * scale_area >= PNG_WARNING_COMPRESSION
        ):
            warnings += (strings.get("warning.maptiles.slow.png"),)
        self.warnings.set_messages(warnings)
        self._update_estimate()

        if not self.submit.running:
            count = "..." if self.scanner.busy else f"{len(self.tiles):,}"
            self.submit.setText(f"{strings.get('button.maptiles')} ({count})")

        error = self._submit_error()
        self.submit_cursor.set(self.running or error is None, strings.get(error or ""))

    def _start_merge(self) -> None:
        if self.running:
            self.tasks.cancel()
            return

        if self.scanner.busy or not self.tiles:
            return

        task = MapTilesTask(
            self.tiles,
            Path(self.output.value.strip()),
            Options(),
            self.encoding.save,
            self.scale.value(),
        )
        self.running = self.tasks.start(task)
        if self.running:
            self.submit.start()
            self.submit_cursor.set(True)
        self._sync()

    def _report(self, event: object) -> None:
        if not self.running:
            return

        match event:
            case TaskStarted():
                self.submit.start(event.total)
                self.submit_cursor.set(True)
            case TaskProgress() | TaskItem() | TaskItemFailure():
                self.submit.advance()

    def _complete(self, summary: object) -> None:
        if self.running and isinstance(summary, TaskSummary):
            self.running = False
            self.submit.finish()
            self._sync()

    def stop(self) -> None:
        self.scanner.stop()

    def _refresh(self, discover_maps: bool = False) -> None:
        maps = None if discover_maps else self._available_maps()
        self._scan_output = self.output.value
        self.scanner.refresh(
            self.source.value.strip(),
            self.game.root.as_posix() if self.game is not None else "",
            self._region(),
            self._fixed_map() or "",
            self._map_name() or "",
            maps,
        )

    def _available_maps(self) -> tuple[str, ...]:
        return tuple(name for index in range(self.map.count()) if isinstance(name := self.map.itemData(index), str))

    def _scan_changed(self) -> None:
        self.tiles = self.scanner.tiles
        self.image_size = self.scanner.image_size
        if self.game is not None:
            self._set_maps(self.scanner.maps, self.scanner.map_name)
        else:
            self._clear_maps()

        if not self.scanner.busy and self.output.value == self._scan_output:
            self._update_output()
        self._sync()

    def _update_estimate(self) -> None:
        if self.image_size is None:
            self.resolution.clear()
            self.estimate.clear()
            return

        bounds = Bounds.parse(self.tiles)
        tile_size = Size(
            self.image_size.width // (bounds.right - bounds.left + 1),
            self.image_size.height // (bounds.bottom - bounds.top + 1),
        )
        image_size = bounds.size(maptiles.scale_size(tile_size, self.scale.value()))
        self.resolution.setText(
            strings.get("maptiles.resolution").format(
                width=image_size.width,
                height=image_size.height,
            )
        )
        value = self.output.value.strip()
        image_format = MapTilesImage.parse(Path(value)) if value else None
        if image_format is None:
            self.estimate.clear()
            return

        pixels = image_size.width * image_size.height
        lower, upper = image_format.estimate(pixels, self.encoding.value)
        lower_mb = max(1, round(lower / 1024**2))
        upper_mb = max(lower_mb, round(upper / 1024**2))
        size = str(lower_mb) if lower_mb == upper_mb else f"{lower_mb}–{upper_mb}"
        self.estimate.setText(strings.get("maptiles.estimate").format(size=size))
