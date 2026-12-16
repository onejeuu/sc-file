from pathlib import Path

import click

from scfile import types
from scfile.app.cli import params
from scfile.app.cli.console import warn
from scfile.app.consts import MAX_WORKERS
from scfile.app.enums import CliCommand, OutputLayout
from scfile.app.feedback import TaskFeedback
from scfile.app.formats import CONVERT_FORMATS
from scfile.app.tasks import execute
from scfile.app.tasks.convert import ConvertTask, OutputDirectory, OutputTarget
from scfile.content import ModelContent
from scfile.core import ModelEncoder
from scfile.enums import FileFormat, OnConflict
from scfile.formats import registry
from scfile.options import Options


@click.command(name=CliCommand.CONVERT)
@click.argument(
    "PATHS",
    type=params.Files,
    nargs=-1,
    required=True,
)
@click.option(
    "-O",
    "--output",
    help="Output file or directory.",
    type=params.OutputPath,
)
@click.option(
    "-F",
    "--mdlformat",
    "--model-format",
    "model_format",
    help="Preferred output format for models.",
    type=params.ModelFormats,
)
@click.option(
    "-I",
    "--include",
    "formats",
    help="Process only these source formats. May be repeated.",
    type=params.InputFormats,
    multiple=True,
)
@click.option(
    "--layout",
    type=params.Layouts,
    default=OutputLayout.ROOTED,
)
@click.option(
    "--skeleton",
    help="Parse armature in models.",
    is_flag=True,
)
@click.option(
    "--animation",
    help="Parse builtin clips in models.",
    is_flag=True,
)
@click.option(
    "--on-conflict",
    type=params.Conflicts,
    default=OnConflict.REPLACE,
    help="What to do when output file already exists.",
)
@click.option(
    "-W",
    "--workers",
    type=click.IntRange(min=0, max=MAX_WORKERS),
    default=None,
    help="Number of worker threads (default: CPU count).",
)
@click.option(
    "-v",
    "--verbose",
    is_flag=True,
    help="Show the result of every processed file.",
)
def convert(
    paths: tuple[Path, ...],
    output: types.OutputPath,
    model_format: FileFormat | None,
    formats: tuple[FileFormat, ...],
    layout: OutputLayout,
    skeleton: bool,
    animation: bool,
    workers: int | None,
    on_conflict: OnConflict,
    verbose: bool,
) -> None:
    """Convert supported files."""

    # Prepare options
    options = Options(
        skeleton=skeleton,
        animation=animation,
        output_formats={ModelContent: model_format} if model_format else {},
        on_conflict=on_conflict,
    )

    if model_format:
        encoder = registry.encoders.get(model_format)
        unsupported = tuple(
            feature
            for feature in options.model_features
            if encoder is None or not issubclass(encoder, ModelEncoder) or not encoder.supports(feature)
        )
        if unsupported:
            features = ", ".join(unsupported)
            warn(f"Requested model feature is not supported by {model_format.upper()}: {features}.")

    singlefile = len(paths) == 1 and paths[0].is_file()

    task = ConvertTask(
        sources=tuple(paths),
        filters=tuple(registry.filters(*(formats or CONVERT_FORMATS))),
        options=options,
        output=OutputTarget(output) if singlefile else OutputDirectory(output),
        layout=layout,
        workers=workers,
        filtered=bool(formats),
    )
    feedback = TaskFeedback(verbose)
    summary = execute(task, feedback)
    feedback.finish(summary)

    if summary.work.failed:
        raise click.exceptions.Exit(1)
