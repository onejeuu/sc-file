"""Terminal output."""

from collections.abc import Iterable

from rich.console import Console, RenderableType
from rich.table import Table
from rich.text import Text

from scfile.app.consts import ACCENT_COLOR, APPLICATION
from scfile.app.formats import FormatSpec
from scfile.enums import FileFormat
from scfile.types import FormatLike


CONSOLE = Console()


def print(
    renderable: RenderableType,
) -> None:
    CONSOLE.print(renderable, highlight=False)


def _message(
    label: str,
    text: str,
    style: str,
) -> None:
    message = Text()
    message.append(f"{label}: ", style=f"bold {style}")
    message.append(text)
    CONSOLE.print(message, highlight=False)


def info(text: str) -> None:
    _message("INFO", text, "blue")


def hint(text: str) -> None:
    _message("HINT", text, "cyan")


def warn(text: str) -> None:
    _message("WARN", text, "yellow")


def error(text: str) -> None:
    _message("ERROR", text, "red")


def unexpected(text: str) -> None:
    _message("UNEXPECTED ERROR", text, "red")


def invalid(text: str) -> None:
    _message("INVALID INPUT", text, "red")


def aborted(text: str) -> None:
    _message("ABORTED", text, "yellow")


def _format_value(value: FormatLike) -> str:
    return value.suffix if isinstance(value, FileFormat) else value


def _format_sources(spec: FormatSpec) -> str:
    groups = tuple(" + ".join(_format_value(value) for value in group) for group in spec.sources)
    separator = "\n" if any(len(group) > 1 for group in spec.sources) else ", "
    return separator.join(groups)


def _format_outputs(spec: FormatSpec) -> str:
    return " / ".join(_format_value(value) for value in spec.outputs)


def version(
    value: str,
    emoji: str,
    specs: Iterable[FormatSpec],
) -> None:
    title = Text(APPLICATION, style=ACCENT_COLOR)
    title.append(f" {value}")
    if emoji:
        title.append(f" {emoji}")

    support = Table.grid(padding=(0, 2))
    support.add_column(style="bold")
    support.add_column(style="cyan")
    support.add_column(style="dim", width=1)
    support.add_column(style="cyan")
    support.add_row("Type", "Game formats", "→", "Standard formats")
    for spec in specs:
        support.add_row(spec.label, _format_sources(spec), "→", _format_outputs(spec))

    CONSOLE.print(title)
    CONSOLE.print()
    CONSOLE.print(support)
