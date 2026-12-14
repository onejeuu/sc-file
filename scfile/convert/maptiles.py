"""Flat map tile assembly operations."""

from collections.abc import Callable, Generator, Iterable, Mapping
from contextlib import contextmanager
from dataclasses import replace
from io import BytesIO
from pathlib import Path
from typing import Any, NamedTuple

from PIL import Image

from scfile import exceptions, formats, types
from scfile.core import Resources
from scfile.options import Options

from . import paths
from .regions import Bounds, CancelCheck, Region, Size


PREFIX = "r."
MIN_TILE_SIZE = 7 * 1024
JPEG_QUALITY = 92
PNG_COMPRESSION = 6

type SaveOptions = Mapping[str, Any]
DEFAULT_SAVE: SaveOptions = {"format": "JPEG", "quality": JPEG_QUALITY}

type Tiles = dict[Region, Path]
type Progress = Callable[[Path], None] | None


class AssembleResult(NamedTuple):
    output: types.ResultPath
    tiles: int


def scan(
    source: types.SourceLike,
    cancelled: CancelCheck = None,
) -> Tiles:
    """Find usable map tiles directly inside a folder."""

    suffix = formats.OlDecoder.suffix()
    if cancelled and cancelled():
        raise exceptions.MergeInterrupted()

    tiles: Tiles = {}
    for path in Path(source).iterdir():
        if cancelled and cancelled():
            raise exceptions.MergeInterrupted()

        if not path.is_file() or path.suffix.lower() != suffix or path.stat().st_size < MIN_TILE_SIZE:
            continue

        if tile := _tile(path):
            tiles[tile[0]] = tile[1]

    return dict(sorted(tiles.items()))


def collect(
    sources: Iterable[types.SourceLike],
    cancelled: CancelCheck = None,
) -> Tiles:
    """Collect map tiles from ordered source folders."""

    tiles: Tiles = {}
    for source in sources:
        if cancelled and cancelled():
            raise exceptions.MergeInterrupted()
        tiles.update(scan(source, cancelled))
    return dict(sorted(tiles.items()))


def measure(
    tiles: Mapping[Region, Path],
    options: Options | None = None,
    cancelled: CancelCheck = None,
    resources: Resources | None = None,
) -> Size:
    """Measure the output image without decoding tile pixels."""

    if not tiles:
        raise exceptions.ConversionError("No map tiles found.")

    options = options if options is not None else Options()
    resources = resources if resources is not None else Resources()
    bounds = Bounds.parse(tiles)
    return bounds.size(_tile_size(tiles, options, cancelled, resources))


def scale_size(size: Size, scale: int) -> Size:
    """Scale a tile size by an integer percentage."""

    return Size(
        max(1, (size.width * scale + 50) // 100),
        max(1, (size.height * scale + 50) // 100),
    )


def assemble(
    source: types.SourceLike,
    output: types.SourceLike,
    options: Options | None = None,
    save: SaveOptions | None = None,
    cancelled: CancelCheck = None,
    progress: Progress = None,
    encoding: Callable[[], None] | None = None,
    resources: Resources | None = None,
    scale: int = 100,
) -> AssembleResult:
    """Assemble map tiles from one folder into an image."""

    output_path = Path(output)
    tiles = scan(source, cancelled)
    if not tiles:
        raise exceptions.ConversionError("No map tiles found.", location=str(source))

    return render(
        tiles,
        output_path,
        options,
        save,
        cancelled,
        progress,
        encoding,
        resources,
        scale=scale,
    )


def render(
    tiles: Mapping[Region, Path],
    output: types.SourceLike,
    options: Options | None = None,
    save: SaveOptions | None = None,
    cancelled: CancelCheck = None,
    progress: Progress = None,
    encoding: Callable[[], None] | None = None,
    resources: Resources | None = None,
    scale: int = 100,
) -> AssembleResult:
    """Assemble normalized map tiles into an image."""

    output_path = Path(output)
    options = options if options is not None else Options()
    resources = resources if resources is not None else Resources()
    save = DEFAULT_SAVE if save is None else save

    if not 1 <= scale <= 100:
        raise exceptions.ConversionError("Scale must be between 1 and 100.")

    if not tiles:
        raise exceptions.ConversionError("No map tiles found.")

    selected = paths.select(output_path, options)
    if not selected:
        return AssembleResult(None, 0)

    output_path = selected
    tiles = dict(sorted(tiles.items()))

    output_path.parent.mkdir(parents=True, exist_ok=True)
    decoder_options = replace(options, ol_max_mipmaps=1)
    bounds = Bounds.parse(tiles)
    tile_size = scale_size(_tile_size(tiles, options, cancelled, resources), scale)
    canvas_size = bounds.size(tile_size)
    canvas = Image.new("RGB", canvas_size)

    try:
        for key, path in tiles.items():
            if cancelled and cancelled():
                raise exceptions.MergeInterrupted()

            with _decode(path, decoder_options, resources) as image:
                _paste(canvas, bounds, key, image, tile_size)

            if progress:
                progress(path)

        with paths.stage(output_path) as temporary:
            if encoding:
                encoding()
            canvas.save(temporary, **save)

    finally:
        canvas.close()

    return AssembleResult(output_path, len(tiles))


def _tile(path: Path) -> tuple[Region, Path] | None:
    if key := Region.parse(path.stem.removeprefix(PREFIX)):
        return key, path


def _tile_size(
    tiles: Mapping[Region, Path],
    options: Options,
    cancelled: CancelCheck,
    resources: Resources,
) -> Size:
    metadata_options = replace(options, ol_max_mipmaps=0)
    sizes: dict[Path, Size] = {}
    for path in tiles.values():
        if cancelled and cancelled():
            raise exceptions.MergeInterrupted()
        sizes[path] = _size(path, metadata_options, resources)

    tile_size = min(sizes.values(), key=lambda size: size.width * size.height)
    for path, size in sizes.items():
        if size.width * tile_size.height != tile_size.width * size.height:
            raise exceptions.ConversionError(
                f"Map tile aspect ratio {size} does not match {tile_size}.",
                location=str(path),
            )

    return tile_size


def _size(path: Path, options: Options, resources: Resources) -> Size:
    with formats.OlDecoder(path, options, resources) as decoder:
        content = decoder.decode()

    size = Size(width=content.width, height=content.height)
    if size.width <= 0 or size.height <= 0:
        raise exceptions.ConversionError("Map tile has invalid size.", location=str(path))
    return size


@contextmanager
def _decode(
    path: Path,
    options: Options,
    resources: Resources,
) -> Generator[Image.Image, None, None]:
    with formats.OlDecoder(path, options, resources) as ol:
        dds = ol.convert(formats.DdsEncoder)

    with Image.open(BytesIO(dds), formats=("DDS",)) as decoded:
        with decoded.convert("RGB") as image:
            yield image


def _paste(
    canvas: Image.Image,
    bounds: Bounds,
    key: Region,
    image: Image.Image,
    tile_size: Size,
) -> None:
    image_size = Size(width=image.width, height=image.height)
    if image_size == tile_size:
        canvas.paste(image, bounds.offset(key, tile_size))
        return

    with image.resize(tile_size, Image.Resampling.LANCZOS) as resized:
        canvas.paste(resized, bounds.offset(key, tile_size))
