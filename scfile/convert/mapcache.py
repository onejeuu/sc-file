"""Map cache merging operations."""

import os
import shutil
from collections import defaultdict
from collections.abc import Iterable
from dataclasses import dataclass
from pathlib import Path
from typing import NamedTuple

from scfile import exceptions, formats
from scfile.content import RegionContent
from scfile.core import Resources
from scfile.options import Options

from . import paths
from .regions import CancelCheck, Region


MDAT_PREFIX = PREFIX = formats.MdatDecoder.prefix
MCA_PREFIX = formats.McaEncoder.prefix
MCA_SUFFIX = formats.McaEncoder.suffix()

BACKUP_SUFFIX = ".bck"

type Regions = dict[Region, list[Path]]


class ScanResult(NamedTuple):
    paths: list[Path]
    errors: list[OSError]


@dataclass(frozen=True, slots=True)
class SourceFailure:
    path: Path
    error: Exception


@dataclass(frozen=True, slots=True)
class MergeResult:
    filename: str | None
    chunks: int
    errors: tuple[SourceFailure, ...]


def is_fragment(path: Path) -> bool:
    return BACKUP_SUFFIX not in path.suffixes and path.stat().st_size > 0


def scan(
    source: Path,
    cancelled: CancelCheck = None,
) -> ScanResult:
    """Find valid map cache files."""

    decoder = formats.MdatDecoder
    suffix = decoder.suffix().lower()

    files: list[Path] = []
    errors: list[OSError] = []

    if source.is_file():
        walk = ((source.parent, (), [source.name]),)
    else:
        walk = os.walk(source, onerror=errors.append)

    for root, _, names in walk:
        if cancelled and cancelled():
            break

        for name in names:
            if cancelled and cancelled():
                break

            path = Path(root, name)
            if path.suffix.lower() != suffix:
                continue

            try:
                if is_fragment(path):
                    files.append(path)

            except OSError as error:
                errors.append(error)

    return ScanResult(sorted(files), errors)


def group(
    paths: Iterable[Path],
) -> Regions:
    """Group map cache paths by region coordinates."""

    grouped: Regions = defaultdict(list)
    prefix = formats.MdatDecoder.prefix

    for path in paths:
        if key := Region.parse(path.stem.removeprefix(prefix)):
            grouped[key].append(path)

    return dict(grouped)


def merge(
    key: Region,
    sources: Iterable[Path],
    output: Path,
    options: Options,
    cancelled: CancelCheck = None,
    resources: Resources | None = None,
) -> MergeResult:
    """
    Merge ``.mdat`` map cache into an ``.mca`` region file.

    Args:
        key: Region coordinates.
        sources: ``.mdat`` cache paths.
        output: Output directory.
        options (optional): Conversion options.
        cancelled (optional): Cancel check function.
        resources (optional): Shared read-only resources of this operation.

    Returns:
        Output filename, merged chunk count and source read failures.
    """

    resources = resources if resources is not None else Resources()
    decoder = formats.MdatDecoder
    encoder = formats.McaEncoder
    region = RegionContent()
    seen: set[int] = set()
    failures: list[SourceFailure] = []
    decoded = False

    for source in sources:
        if cancelled and cancelled():
            raise exceptions.MergeInterrupted()

        try:
            with decoder(source, options, resources) as mdat:
                data = mdat.decode()

        except (exceptions.ScFileException, OSError) as error:
            failures.append(SourceFailure(source, error))
            continue

        decoded = True

        for chunk in data.chunks:
            if chunk.index not in seen:
                region.chunks.append(chunk)
                seen.add(chunk.index)

    if cancelled and cancelled():
        raise exceptions.MergeInterrupted()

    if failures and not decoded:
        return MergeResult(None, 0, tuple(failures))

    region.x, region.z = key
    filename = f"{encoder.prefix}{region.x}.{region.z}{encoder.suffix()}"
    target = output / filename

    with paths.stage(target) as temporary:
        with encoder(region, options, output=temporary, resources=resources) as mca:
            mca.encode()

        if cancelled and cancelled():
            raise exceptions.MergeInterrupted()

        if options.mca_backup and target.exists():
            backup = target.with_suffix(f"{encoder.suffix()}{BACKUP_SUFFIX}")
            if not backup.exists():
                with paths.stage(backup) as tmp:
                    shutil.copy2(target, tmp)

    return MergeResult(filename, len(region.chunks), tuple(failures))
