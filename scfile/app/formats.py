from dataclasses import dataclass
from typing import Literal

from scfile.app.consts import MODEL_FORMAT_ORDER
from scfile.app.enums import CliCommand
from scfile.content import ModelContent
from scfile.core import ModelEncoder
from scfile.enums import FileFormat
from scfile.formats import registry
from scfile.types import FormatLike


type FormatSpecId = Literal[
    "models",
    "textures",
    "images",
    "texarr",
    "nbt",
    "animate",
    "maptiles",
    "mapcache",
]
"""Format specification identifier."""


@dataclass(frozen=True, slots=True)
class FormatSpec:
    """Supported formats for an operation."""

    emoji: str
    label: str
    command: CliCommand
    formats: tuple[FileFormat, ...]
    sources: tuple[tuple[FormatLike, ...], ...]
    outputs: tuple[FormatLike, ...]


FORMAT_SPECS: dict[FormatSpecId, FormatSpec] = {
    "models": FormatSpec(
        emoji="🧊",
        label="Model",
        command=CliCommand.CONVERT,
        formats=(
            FileFormat.MCSA,
            FileFormat.MCSB,
            FileFormat.MCVD,
            FileFormat.EFKMODEL,
        ),
        sources=((FileFormat.MCSB,), (FileFormat.EFKMODEL,), (FileFormat.MCSA,)),
        outputs=(FileFormat.OBJ, FileFormat.GLB, FileFormat.FBX),
    ),
    "textures": FormatSpec(
        emoji="🧱",
        label="Texture",
        command=CliCommand.CONVERT,
        formats=(FileFormat.OL,),
        sources=((FileFormat.OL,),),
        outputs=(FileFormat.DDS,),
    ),
    "images": FormatSpec(
        emoji="🖼️",
        label="Image",
        command=CliCommand.CONVERT,
        formats=(FileFormat.MIC,),
        sources=((FileFormat.MIC,),),
        outputs=(FileFormat.PNG,),
    ),
    "texarr": FormatSpec(
        emoji="🗃️",
        label="TextureArray",
        command=CliCommand.CONVERT,
        formats=(FileFormat.TEXARR,),
        sources=((FileFormat.TEXARR,),),
        outputs=(FileFormat.ZIP,),
    ),
    "nbt": FormatSpec(
        emoji="📄",
        label="NBT",
        command=CliCommand.CONVERT,
        formats=(FileFormat.NBT,),
        sources=(("itemnames.dat",), ("common",), ("prefs",), ("sd*",)),
        outputs=(FileFormat.JSON,),
    ),
    "animate": FormatSpec(
        emoji="🌀",
        label="Animation",
        command=CliCommand.ANIMATE,
        formats=(FileFormat.MCVD, FileFormat.MCAL, FileFormat.MCSB),
        sources=(
            (FileFormat.MCVD, FileFormat.MCSB),
            (FileFormat.MCAL, FileFormat.MCSB),
        ),
        outputs=(FileFormat.GLB,),
    ),
    "maptiles": FormatSpec(
        emoji="🗺️",
        label="Map Tiles",
        command=CliCommand.MAPTILES,
        formats=(FileFormat.OL,),
        sources=(("pda/*.ol",),),
        outputs=(".jpeg", FileFormat.PNG),
    ),
    "mapcache": FormatSpec(
        emoji="⛰️",
        label="Map Region",
        command=CliCommand.MAPCACHE,
        formats=(FileFormat.MDAT,),
        sources=((FileFormat.MDAT,),),
        outputs=(FileFormat.MCA,),
    ),
}

CONVERT_FORMATS: tuple[FileFormat, ...] = tuple(
    fmt for spec in FORMAT_SPECS.values() if spec.command is CliCommand.CONVERT for fmt in spec.formats
)


def model_formats() -> tuple[FileFormat, ...]:
    available = {
        format
        for format, encoder in registry.encoders.items()
        if encoder.content_type is ModelContent and issubclass(encoder, ModelEncoder)
    }
    preferred = tuple(fmt for fmt in MODEL_FORMAT_ORDER if fmt in available)
    remaining = tuple(sorted(available.difference(MODEL_FORMAT_ORDER)))
    return (*preferred, *remaining)
