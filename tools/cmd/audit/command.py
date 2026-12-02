from pathlib import Path

import click
from rich.console import Console

from tools.cmd import tools

from . import config, runner
from .audit import Audit
from .relations import NAMES as RELATION_NAMES


@tools.command()
@click.argument(
    "PATH",
    required=False,
    type=click.Path(path_type=Path, file_okay=False),
)
@click.option(
    "-F",
    "--formats",
    type=click.Choice((*config.FORMATS, "all"), case_sensitive=False),
    multiple=True,
    help="Formats to check. Repeat for multiple formats or use -F all.",
)
@click.option(
    "-R",
    "--relations",
    type=click.Choice((*RELATION_NAMES, "all"), case_sensitive=False),
    multiple=True,
    help="Relations to check. Repeat for multiple relations or use -R all.",
)
@click.option(
    "-W",
    "--workers",
    type=click.IntRange(min=0),
    help="Worker threads.",
)
@click.option(
    "--animation",
    is_flag=True,
    default=None,
    help="Parse model skeletons and animations.",
)
@click.option(
    "--stats",
    is_flag=True,
    default=None,
    help="Write statistics.",
)
@click.option(
    "--mdat-extended",
    is_flag=True,
    default=None,
    help="Parse full MDAT chunk data.",
)
def audit(
    path: Path | None,
    formats: tuple[str, ...],
    relations: tuple[str, ...],
    workers: int | None,
    animation: bool | None,
    mdat_extended: bool | None,
    stats: bool | None,
) -> None:
    if "all" in formats:
        formats = config.FORMATS
    if "all" in relations:
        relations = RELATION_NAMES
    settings = config.resolve(path, formats, relations, workers, animation, mdat_extended, stats)

    try:
        code = Audit(settings, Console()).run()

    except runner.PlanError as error:
        raise click.ClickException(str(error)) from None

    raise SystemExit(code)
