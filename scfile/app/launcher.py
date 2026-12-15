import io
import multiprocessing
import sys
from typing import Never

import click
from rich.text import Text

from .cli import console
from .cli import run as run_cli


def _prepare_streams() -> None:
    """Make output encoding safe for status glyphs like ``✓``.

    Windows consoles may use a legacy code page (for example cp1251) that
    cannot encode the progress markers, which raises ``UnicodeEncodeError``
    while rendering. Prefer UTF-8 and never fail on an unencodable character.
    """

    for stream in (sys.stdout, sys.stderr):
        reconfigure = getattr(stream, "reconfigure", None)
        if reconfigure is None:
            continue

        try:
            reconfigure(encoding="utf-8", errors="replace")
        except (OSError, ValueError):
            try:
                reconfigure(errors="replace")
            except (OSError, ValueError, AttributeError):
                pass


def run_gui() -> int:  # pragma: no cover
    try:
        from .gui import application

        console.info("GUI started")
        return application.run()

    except ImportError:
        console.error("GUI could not be loaded.")
        console.print(
            Text.assemble(
                "\nFor an installed package:\n",
                ('  pip install "sc-file[gui]" -U', "cyan"),
                "\n\nFor local development:\n",
                ("  uv sync --extra gui", "cyan"),
                "\n\nFor headless environments, use the command line:\n",
                ("  scfile --help", "cyan"),
            )
        )
        return 1


def main() -> Never:
    _prepare_streams()

    try:
        multiprocessing.freeze_support()

        args = sys.argv[1:]
        if not args:
            status = run_gui()
        else:
            status = run_cli(args)

    except click.ClickException as error:
        console.invalid(str(error))
        status = error.exit_code

    except (KeyboardInterrupt, click.exceptions.Abort):
        console.aborted("Operation aborted.")
        status = 130

    sys.exit(status)
