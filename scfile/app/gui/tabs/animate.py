from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from PySide6.QtCore import QSignalBlocker, QSize, Qt, Signal
from PySide6.QtWidgets import (
    QButtonGroup,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QSizePolicy,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from scfile import convert
from scfile.app.game import GameRoot
from scfile.app.gui import strings
from scfile.app.gui.settings import Settings
from scfile.app.gui.styles import MAX_FORM_WIDTH, Styles
from scfile.app.gui.tasks import TaskManager
from scfile.app.gui.widgets.card import CardWidget
from scfile.app.gui.widgets.disabled import DisabledCursor
from scfile.app.gui.widgets.option import OptionWidget
from scfile.app.gui.widgets.path import PathField
from scfile.app.gui.widgets.warnings import WarningsWidget
from scfile.app.tasks.animate import AnimateTask
from scfile.options import Options


LABEL_WIDTH = 136


@dataclass(frozen=True, slots=True)
class PathRule:
    widget: PathField
    suffix: str
    error: str
    required: bool = True
    default: str | None = None


def _valid(rule: PathRule) -> bool:
    value = rule.widget.value.strip()
    path = Path(value)
    return (not rule.required and not value) or (bool(value) and path.is_file() and path.suffix.lower() == rule.suffix)


class AnimationForm(QWidget):
    changed = Signal()
    source_changed = Signal()
    defaults_requested = Signal()
    title = ""
    description = ""
    formats: tuple[str, str] = ("", "")
    source: PathField
    model: PathField
    output: PathField

    def __init__(self):
        super().__init__()
        self.rules: list[PathRule] = []
        self.touched: set[PathField] = set()
        self.output_touched = False

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        column = QWidget()
        column.setMaximumWidth(MAX_FORM_WIDTH)
        layout.addWidget(column)
        layout.addStretch()

        self.form_layout = QVBoxLayout(column)
        self.form_layout.setContentsMargins(0, 0, 0, 0)
        self.form_layout.setSpacing(16)

        self.source_card = CardWidget(strings.get("label.form.sources"))
        self.inputs = self.source_card.content
        self.form_layout.addWidget(self.source_card)

        self.result_card = CardWidget()
        self.options_widget = QWidget()
        self.options = QVBoxLayout(self.options_widget)
        self.options.setContentsMargins(0, 0, 0, 0)
        self.options.setSpacing(10)
        self.options_widget.hide()
        self.result_card.content.addWidget(self.options_widget)
        self.form_layout.addWidget(self.result_card)

    @property
    def warnings(self) -> tuple[str, ...]:
        return ()

    @property
    def source_path(self) -> Path:
        return Path(self.source.value.strip())

    @property
    def model_path(self) -> Path:
        return Path(self.model.value.strip())

    def add_path(
        self,
        *,
        label: str,
        caption: str,
        placeholder: str,
        suffix: str,
        error: str,
        required: bool = True,
        default: str | None = None,
    ) -> PathField:
        file_type = suffix.removeprefix(".").upper()
        path = PathField(
            label,
            placeholder=placeholder,
            caption=caption,
            mode="open",
            file_filter=f"{file_type} (*{suffix})",
            inline_label_width=LABEL_WIDTH,
            label_suffix=suffix,
        )
        path.changed.connect(lambda _: self._touch_input(path))
        if default is not None:
            path.reset_requested.connect(self.defaults_requested.emit)
        self.rules.append(PathRule(path, suffix, error, required, default))
        self.inputs.addWidget(path)
        return path

    def resolve_paths(self, game: GameRoot | None) -> None:
        if game is None:
            return

        for rule in self.rules:
            value = rule.widget.value.strip()
            if value and (resolved := game.resolve_asset(value)):
                with QSignalBlocker(rule.widget):
                    rule.widget.value = resolved.as_posix()

    def apply_defaults(self, game: GameRoot | None) -> None:
        if game is None:
            return

        for rule in self.rules:
            if rule.default is not None and not rule.widget.value.strip():
                if resolved := game.resolve_asset(rule.default):
                    rule.widget.value = resolved.as_posix()

    def add_output(self, changed: Callable[[str], None]) -> None:
        self.output = PathField(
            strings.get("label.form.output"),
            placeholder=strings.get("placeholder.path"),
            caption=strings.get("dialog.animate.output"),
            mode="save",
            file_filter="GLB (*.glb)",
            default_suffix=".glb",
            inline_label_width=LABEL_WIDTH,
            label_suffix=".glb",
        )
        self.output.changed.connect(changed)
        self.result_card.content.insertWidget(0, self.output)

    def validation_error(self) -> str | None:
        invalid = {rule.widget for rule in self.rules if not _valid(rule)}
        for rule in self.rules:
            error = strings.get(rule.error) if rule.widget in self.touched and rule.widget in invalid else None
            rule.widget.set_error(error)

        return next((rule.error for rule in self.rules if rule.widget in invalid), None)

    def _touch_input(self, path: PathField) -> None:
        self.touched.add(path)
        self.changed.emit()


class ArmsForm(AnimationForm):
    title = "mode.animate.arms"
    description = "mode.animate.arms.description"
    formats = ("MCVD", "MCSB")

    def __init__(self):
        super().__init__()
        self.source = self.add_path(
            label=strings.get("label.animate.mcvd"),
            caption=strings.get("dialog.animate.mcvd"),
            placeholder="highpoly/animations/wpn_fp_gun.mcvd",
            suffix=".mcvd",
            error="tooltip.animate.invalid.mcvd",
        )
        self.source.text_changed.connect(self.source_changed)

        self.model = self.add_path(
            label=strings.get("label.animate.weapon"),
            caption=strings.get("dialog.animate.mcsb"),
            placeholder="weapons/models/gun/gun.mcsb",
            suffix=".mcsb",
            error="tooltip.animate.invalid.mcsb",
            required=False,
        )
        self.hands = self.add_path(
            label=strings.get("label.animate.hands"),
            caption=strings.get("dialog.animate.mcsb"),
            placeholder="highpoly/hands.mcsb",
            suffix=".mcsb",
            error="tooltip.animate.invalid.mcsb",
            required=False,
            default="highpoly/character_hands.mcsb",
        )

    @property
    def warnings(self) -> tuple[str, ...]:
        name = self.source_path.stem.lower()
        is_mcvd = self.source_path.suffix.lower() == ".mcvd"
        return (
            (strings.get("warning.animate.invalid.weaponfp"),)
            if is_mcvd and "fp_" not in name and "wpn_" not in name
            else ()
        )

    def create_task(self, output: Path) -> AnimateTask:
        weapon = Path(value) if (value := self.model.value.strip()) else None
        hands = Path(value) if (value := self.hands.value.strip()) else None

        return AnimateTask(
            operation=convert.animate.arms,
            source=self.source_path,
            models=(weapon, hands),
            output=output,
        )

    def validation_error(self) -> str | None:
        error = super().validation_error()
        if error is not None or self.model.value.strip() or self.hands.value.strip():
            return error
        return "tooltip.animate.invalid.arms"


class BodyForm(AnimationForm):
    title = "mode.animate.body"
    description = "mode.animate.body.description"
    formats = ("MCAL", "MCSB")

    def __init__(self):
        super().__init__()
        self.source = self.add_path(
            label=strings.get("label.animate.mcal"),
            caption=strings.get("dialog.animate.mcal"),
            placeholder="highpoly/character/pack.mcal",
            suffix=".mcal",
            error="tooltip.animate.invalid.mcal",
        )
        self.source.text_changed.connect(self.source_changed)
        self.model = self.add_path(
            label=strings.get("label.animate.mcsb"),
            caption=strings.get("dialog.animate.mcsb"),
            placeholder="highpoly/character/model.mcsb",
            suffix=".mcsb",
            error="tooltip.animate.invalid.mcsb",
        )
        self.mcal_extended = OptionWidget(
            strings.get("option.animate.body.extended"),
        )
        self.options.addWidget(self.mcal_extended)
        self.options_widget.show()

    def create_task(self, output: Path) -> AnimateTask:
        return AnimateTask(
            operation=convert.animate.body,
            source=self.source_path,
            models=(self.model_path,),
            output=output,
            options=Options(mcal_extended=self.mcal_extended.checked),
        )


class FaceForm(AnimationForm):
    title = "mode.animate.face"
    description = "mode.animate.face.description"
    formats = ("MCVD", "MCSB")

    def __init__(self):
        super().__init__()
        self.source = self.add_path(
            label=strings.get("label.animate.mcvd"),
            caption=strings.get("dialog.animate.mcvd"),
            placeholder="highpoly/lipsync/character.mcvd",
            suffix=".mcvd",
            error="tooltip.animate.invalid.mcvd",
        )
        self.source.text_changed.connect(self.source_changed)
        self.model = self.add_path(
            label=strings.get("label.animate.head"),
            caption=strings.get("dialog.animate.mcsb"),
            placeholder="stalkerplayer/heads/character.mcsb",
            suffix=".mcsb",
            error="tooltip.animate.invalid.mcsb",
        )

    def create_task(self, output: Path) -> AnimateTask:
        return AnimateTask(
            operation=convert.animate.face,
            source=self.source_path,
            models=(self.model_path,),
            output=output,
        )


class ModeCard(QPushButton):
    def __init__(self, form: AnimationForm):
        super().__init__()
        self.setObjectName("animateMode")
        self.setCheckable(True)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self.setStyleSheet(Styles.ANIMATE_MODE_CARD)
        self.setAccessibleName(strings.get(form.title))
        self.setAccessibleDescription(strings.get(form.description))

        layout = QVBoxLayout(self)
        self.card_layout = layout
        layout.setContentsMargins(12, 10, 12, 10)
        layout.setSpacing(8)

        self.title = QLabel(strings.get(form.title))
        self.title.setObjectName("animateModeTitle")
        self.title.setWordWrap(True)
        self.title.setAlignment(Qt.AlignmentFlag.AlignTop)
        self.title.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Preferred)
        self.title.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        layout.addWidget(self.title)

        self.description = QLabel(strings.get(form.description))
        self.description.setObjectName("animateModeDescription")
        self.description.setWordWrap(True)
        self.description.setAlignment(Qt.AlignmentFlag.AlignTop)
        self.description.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        layout.addWidget(self.description, 1)

        formats = QHBoxLayout()
        formats.setContentsMargins(0, 0, 0, 0)
        formats.setSpacing(6)
        self.format_labels: list[QLabel] = []

        for index, value in enumerate(form.formats):
            if index:
                separator = QLabel("+", self)
                separator.setObjectName("animateModeSeparator")
                separator.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
                formats.addWidget(separator)

            label = QLabel(value, self)
            label.setObjectName("animateModeFormat")
            label.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)
            label.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
            formats.addWidget(label)
            self.format_labels.append(label)

        formats.addStretch()
        self.formats_layout = formats
        layout.addLayout(formats)
        self.toggled.connect(self._update_title)
        self._update_title(self.isChecked())

    def minimumSizeHint(self) -> QSize:
        return self.card_layout.minimumSize()

    def sizeHint(self) -> QSize:
        return self.card_layout.sizeHint()

    def _update_title(self, checked: bool) -> None:
        for label in (self.title, *self.format_labels):
            label.setProperty("checked", checked)
            style = label.style()
            style.unpolish(label)
            style.polish(label)


class ModeSelector(QWidget):
    current_changed = Signal(int)

    def __init__(self, forms: tuple[AnimationForm, ...]):
        super().__init__()
        self.setMaximumWidth(MAX_FORM_WIDTH)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)

        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(8)

        self.group = QButtonGroup(self)
        self.group.setExclusive(True)
        self.group.idToggled.connect(self._on_toggled)
        self.cards: list[ModeCard] = []

        for index, form in enumerate(forms):
            button = ModeCard(form)
            self.group.addButton(button, index)
            self.cards.append(button)
            layout.addWidget(button, 1)

        if self.cards:
            self.cards[0].setChecked(True)

    def count(self) -> int:
        return len(self.cards)

    def current_index(self) -> int:
        return self.group.checkedId()

    def set_current_index(self, index: int) -> None:
        if 0 <= index < len(self.cards):
            self.cards[index].setChecked(True)

    def _on_toggled(self, index: int, checked: bool) -> None:
        if checked:
            self.current_changed.emit(index)


type Form = ArmsForm | BodyForm | FaceForm


class AnimateTab(QWidget):
    def __init__(self, tasks: TaskManager, settings: Settings):
        super().__init__()
        self.tasks = tasks
        self.settings = settings
        self.forms: tuple[Form, ...] = (ArmsForm(), FaceForm(), BodyForm())
        self._build_ui()

        self.tasks.busy_changed.connect(self._sync)
        self._apply_defaults()
        self._source_changed()

    @property
    def form(self) -> Form:
        return self.forms[self.stack.currentIndex()]

    @property
    def output(self) -> PathField:
        return self.form.output

    def _build_ui(self) -> None:
        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 16, 16, 0)
        layout.setSpacing(16)

        self.stack = QStackedWidget()
        title = QLabel(strings.get("title.animate"))
        title.setStyleSheet(Styles.TITLE)
        layout.addWidget(title)

        self._build_modes()
        layout.addWidget(self.modes)
        for form in self.forms:
            form.changed.connect(lambda form=form: self._inputs_changed(form))
            form.source_changed.connect(lambda form=form: self._source_changed(form))
            form.defaults_requested.connect(lambda form=form: self._apply_defaults(form))
            self.stack.addWidget(form)
            form.add_output(lambda value, form=form: self._output_changed(value, form))
            form.output.reset_requested.connect(lambda form=form: self._restore_default_output(form))
        layout.addWidget(self.stack, 1)

        self.warnings = WarningsWidget()
        self.warnings.setMaximumWidth(MAX_FORM_WIDTH)
        layout.addWidget(self.warnings)

        self.submit = QPushButton(strings.get("button.animate"))
        self.submit.setFixedHeight(54)
        self.submit.setStyleSheet(Styles.BUTTON_ACCENT)
        self.submit.setCursor(Qt.CursorShape.PointingHandCursor)
        self.submit.clicked.connect(self._start_export)
        layout.addWidget(self.submit)
        self.submit_cursor = DisabledCursor(self.submit)

    def _build_modes(self) -> None:
        self.modes = ModeSelector(self.forms)
        self.modes.current_changed.connect(self._change_form)

    def _change_form(self, index: int) -> None:
        self.stack.setCurrentIndex(index)
        self._sync()

    def apply_export_path(self, path: Path) -> None:
        self.settings.export_path = path
        self._source_changed()

    def apply_path_resolution(self) -> None:
        if self.settings.resolve_paths:
            self._apply_defaults()
            self._source_changed()
        else:
            self._sync()

    def apply_game_root(self) -> None:
        self._apply_defaults()
        self._source_changed()

    def _output_changed(self, _: str, form: Form | None = None) -> None:
        form = form or self.form
        form.output_touched = True
        self._sync()

    def _output_invalid(self) -> bool:
        return Path(self.output.value.strip()).suffix.lower() != ".glb"

    def _restore_default_output(self, form: Form) -> None:
        if output := self._suggested_output(form):
            form.output.value = output.as_posix()
            self._sync()

    def _game(self) -> GameRoot | None:
        if not self.settings.resolve_paths or self.settings.game_root is None:
            return None

        return GameRoot.from_path(self.settings.game_root)

    def _submit_error(self) -> str | None:
        errors = (
            "tooltip.task.busy" if self.tasks.busy else None,
            self.form.validation_error(),
            "tooltip.animate.invalid.output" if self._output_invalid() else None,
        )
        return next((error for error in errors if error), None)

    def _suggested_output(self, form: Form) -> Path | None:
        if not self.settings.resolve_paths or not _valid(form.rules[0]):
            return None

        source = form.source.value.strip()
        return self.settings.export_path / Path(source).with_suffix(".glb").name

    def _inputs_changed(self, form: Form | None = None) -> None:
        (form or self.form).resolve_paths(self._game())
        self._sync()

    def _apply_defaults(self, form: Form | None = None) -> None:
        forms = (form,) if form is not None else self.forms
        game = self._game()
        for item in forms:
            item.apply_defaults(game)
        self._sync()

    def _source_changed(self, form: Form | None = None) -> None:
        form = form or self.form
        form.resolve_paths(self._game())

        output = self._suggested_output(form)
        if output is not None:
            form.output.value = output.as_posix()
        elif self.settings.resolve_paths:
            form.output.value = ""

        self._sync()

    def _sync(self) -> None:
        form = self.form
        output = form.output
        suggested = self._suggested_output(form)
        output.initial_path = (suggested or self.settings.export_path).as_posix()

        error = (
            strings.get("tooltip.animate.invalid.output") if form.output_touched and self._output_invalid() else None
        )
        output.set_error(error)
        output_path = Path(output.value.strip())
        warnings = form.warnings
        if output_path.is_file() and not self._output_invalid():
            warnings += (strings.get("warning.animate.overwrite"),)
        self.warnings.set_messages(warnings)

        error = self._submit_error()
        self.submit_cursor.set(error is None, strings.get(error or ""))

    def _start_export(self) -> None:
        self.tasks.start(self.form.create_task(Path(self.output.value.strip())))
        self._sync()
