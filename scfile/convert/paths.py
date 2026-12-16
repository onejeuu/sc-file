"""Conversion path management."""

import os
import stat
from collections.abc import Collection, Generator
from contextlib import contextmanager
from pathlib import Path

from scfile import exceptions, types
from scfile.enums import OnConflict
from scfile.options import Options


def source(
    value: types.SourceLike,
) -> Path:
    """Require one regular source file."""

    path = Path(value)
    if not path.exists() or not path.is_file():
        raise exceptions.FileNotFound(str(path))

    return path


def output(
    source: Path,
    value: types.OutputLike,
    suffix: str,
    options: Options,
) -> types.ResultPath:
    """Choose an output path under the conflict policy."""

    path = destination(source, value, suffix)
    return select(path, options)


def select(
    path: Path,
    options: Options,
    assigned: Collection[Path] = (),
) -> types.ResultPath:
    """Apply the conflict policy to an exact output path."""

    match options.on_conflict:
        case OnConflict.SKIP if path.exists() or path in assigned:
            return None
        case OnConflict.RENAME:
            return unique(path, assigned)
        case _:
            return path


def destination(
    source: Path,
    output: types.OutputLike,
    suffix: str,
) -> Path:
    """Resolve a file or directory output path."""

    path = Path(output or source.parent)

    if not path.is_dir() and path.suffix.lower() == suffix:
        dest = path
    else:
        dest = path / f"{source.stem}{suffix}"

    return dest


def unique(
    path: Path,
    assigned: Collection[Path] = (),
) -> Path:
    """Append a counter when the path already exists."""

    filename, suffix = path.stem, path.suffix
    counter = 1

    while path.exists() or path in assigned:
        path = path.parent / Path(f"{filename} ({counter}){suffix}")
        counter += 1

    return path


@contextmanager
def stage(
    output: Path,
) -> Generator[Path]:
    """Stage an output and create its destination directory only when publishing."""

    parent = output.parent
    while not parent.exists():
        parent = parent.parent

    for _ in range(128):
        candidate = parent / f".{output.name}.{os.urandom(6).hex()}.tmp"
        try:
            candidate.touch(exist_ok=False)
            tmp = candidate
            break

        except FileExistsError:
            continue

    else:
        raise FileExistsError(f"Could not create temporary output for '{output}'")

    try:
        yield tmp
        output.parent.mkdir(exist_ok=True, parents=True)
        if output.exists():
            output.chmod(output.stat().st_mode | stat.S_IWRITE)
        tmp.replace(output)

    except BaseException as error:
        try:
            tmp.unlink(missing_ok=True)

        except OSError as tmperror:
            error.add_note(f"Could not remove temporary output '{tmp}': {tmperror}")
        raise
