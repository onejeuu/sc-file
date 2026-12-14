"""File conversion operations."""

from pathlib import Path
from typing import Optional

from scfile import exceptions, types
from scfile.content import BaseContent, RegionContent, TextureContent
from scfile.convert.regions import Region
from scfile.core import Decoder, Encoder, Resources
from scfile.formats import registry
from scfile.io import StructReader, StructWriter
from scfile.options import Options

from . import paths


def format(
    source: types.SourceLike,
) -> str:
    """Resolve source format from its name."""

    if decoder := registry.match(source):
        return str(decoder.format)

    return Path(source).suffix.lower().lstrip(".")


def manual[
    ContentType: BaseContent,
    ReaderType: StructReader,
    WriterType: StructWriter,
](
    decoder: type[Decoder[ContentType, ReaderType]],
    encoder: type[Encoder[ContentType, WriterType]],
    source: types.SourceLike,
    output: types.OutputLike = None,
    options: Optional[Options] = None,
    resources: Resources | None = None,
) -> types.ResultPath:
    """
    Convert one file with selected handlers.

    Args:
        decoder: Handler class used to decode the source.
        encoder: Handler class used to encode the output.
        source: Source file path.
        output (optional): Output file or directory.
        options (optional): Conversion options.
        resources (optional): Resources shared by handlers in this operation.

    Returns:
        Output path on success, or ``None`` on skip.
    """

    options = options if options is not None else Options()
    resources = resources if resources is not None else Resources()

    src = paths.source(source)

    region = Region(0, 0)
    if decoder.content_type is RegionContent:
        region = Region.parse(src.stem.removeprefix(decoder.prefix)) or region

    out = paths.output(
        src.with_stem(f"{encoder.prefix}{region.x}.{region.z}") if decoder.content_type is RegionContent else src,
        output,
        encoder.suffix(),
        options,
    )

    if out is None:
        return

    with decoder(src, options, resources) as dec:
        content = dec.decode()

    if isinstance(content, RegionContent):
        content.x, content.z = region

    if isinstance(content, TextureContent) and not content.texture.mipmap_count:
        raise exceptions.ConversionError(
            "Cannot convert a texture without mipmaps.",
            location=str(src),
        )

    with paths.stage(out) as tmp:
        with encoder(content, options, output=tmp, resources=resources) as enc:
            enc.encode()

    return out


def auto(
    source: types.SourceLike,
    output: types.OutputLike = None,
    options: Optional[Options] = None,
    resources: Resources | None = None,
) -> types.ResultPath:
    """
    Convert one file with handlers resolved based on name and options.

    Args:
        source: Source file path.
        output (optional): Output file or directory.
        options (optional): Conversion options.
        resources (optional): Resources shared by handlers in this operation.

    Returns:
        Output path on success, or ``None`` on skip.
    """

    options = options if options is not None else Options()

    src = Path(source)
    decoder = registry.match(src)

    if decoder is None:
        raise exceptions.UnknownFormatError(str(src), src.suffix)

    if not decoder.standalone:
        return

    target = options.output_formats[decoder.content_type]
    conversion = registry.conversions.get((decoder.format, target))
    if conversion is None:
        raise exceptions.ConversionError(
            f"Cannot convert '{decoder.format}' to '{target}'.",
            location=str(src),
        )

    return manual(
        conversion.decoder,
        conversion.encoder,
        src,
        output,
        options,
        resources,
    )
