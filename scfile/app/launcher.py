import io
import multiprocessing
import sys
from contextlib import suppress
from typing import Never

import click
from rich.text import Text

from .cli import console
from .cli import run as run_cli


def _prepare_streams() -> None:
    for stream in (sys.stdout, sys.stderr):
        if isinstance(stream, io.TextIOWrapper):
            with suppress(OSError, ValueError):
                stream.reconfigure(encoding="utf-8", errors="replace")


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
    multiprocessing.freeze_support()
    _prepare_streams()

    for stream in (sys.stdout, sys.stderr):
        if isinstance(stream, io.TextIOWrapper):
            stream.reconfigure(encoding="utf-8", errors="replace")

    try:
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
