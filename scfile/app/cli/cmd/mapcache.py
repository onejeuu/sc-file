from typing import cast

import click

from scfile import types
from scfile.app.cli import params
from scfile.app.cli.console import warn
from scfile.app.consts import MAX_WORKERS
from scfile.app.enums import CliCommand
from scfile.app.feedback import TaskFeedback
from scfile.app.mapcache import load_block_mappings, supported_version_from_path, version_from_path
from scfile.app.tasks import execute
from scfile.app.tasks.mapcache import MapCacheTask
from scfile.exceptions import BlockMappingError
from scfile.formats.mca import mappings
from scfile.formats.mdat.versions import SUPPORTED_VERSIONS
from scfile.options import MdatVersion, Options


@click.command(name=CliCommand.MAPCACHE)
@click.argument(
    "SOURCE",
    type=params.MapCacheSource,
    nargs=1,
    required=True,
)
@click.option(
    "-O",
    "--output",
    help="Output results directory.",
    type=params.OutputDir,
)
@click.option(
    "-W",
    "--workers",
    type=click.IntRange(min=0, max=MAX_WORKERS),
    default=None,
    help="Number of worker processes (default: CPU count).",
)
@click.option(
    "--biomes/--no-biomes",
    default=True,
    help="Export biome data.",
)
@click.option(
    "--tiles/--no-tiles",
    "mdat_materials",
    default=True,
    help="Apply tile material records to terrain.",
)
@click.option(
    "--backup/--no-backup",
    default=True,
    help="Keep the original region before its first replacement.",
)
@click.option(
    "--version",
    type=click.Choice(tuple(str(version) for version in SUPPORTED_VERSIONS)),
    default=None,
    help="MDAT major version (default: latest).",
)
@click.option(
    "--blocks",
    "blocks",
    multiple=True,
    metavar="MAPPING",
    default=(mappings.DEFAULT,),
    help="Block mapping layer: vanilla, resourcepack, identity, a JSON file, or an inline JSON object. May be repeated.",
)
@click.option(
    "-v",
    "--verbose",
    is_flag=True,
    help="Show the result of every processed region.",
)
def mapcache(
    source: types.SourcePath,
    output: types.OutputPath,
    workers: int | None,
    biomes: bool,
    mdat_materials: bool,
    backup: bool,
    version: str | None,
    blocks: tuple[str, ...],
    verbose: bool,
) -> None:
    """Merge map cache regions."""

    detected = version_from_path(source)
    if detected is not None and supported_version_from_path(source) is None:
        selected = f"v{version}" if version is not None else "the latest supported version"
        warn(f"Unsupported MDAT version in path: {detected}. Using {selected}.")

    try:
        mca_mappings = load_block_mappings(blocks)

    except BlockMappingError as error:
        raise click.BadParameter(str(error), param_hint="--blocks") from error

    options = Options(
        mdat_biomes=biomes,
        mdat_materials=mdat_materials,
        mca_backup=backup,
        mdat_version=cast(MdatVersion, int(version)) if version is not None else supported_version_from_path(source),
        mca_mappings=mca_mappings,
    )
    feedback = TaskFeedback(verbose)
    summary = execute(MapCacheTask(source, output, options, workers), feedback)
    feedback.finish(summary)

    if summary.work.failed:
        raise click.exceptions.Exit(1)
