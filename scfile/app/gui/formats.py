from dataclasses import dataclass

from scfile.app.formats import FORMAT_SPECS, FormatSpecId
from scfile.content import BaseContent
from scfile.enums import FileFormat
from scfile.formats import registry


@dataclass(frozen=True, slots=True)
class FormatGroup:
    """Selection group."""

    name: str
    label: str
    display: tuple[str, ...]
    spec: FormatSpecId

    @property
    def formats(self) -> tuple[FileFormat, ...]:
        return FORMAT_SPECS[self.spec].formats

    @property
    def filters(self) -> tuple[str, ...]:
        return tuple(sorted(registry.filters(*self.formats)))

    @property
    def content_type(self) -> type[BaseContent]:
        return registry.decoders[self.formats[0]].content_type


FORMAT_GROUPS = (
    FormatGroup(
        name="models",
        label="format.models",
        display=(".mcsb", ".mcvd", ".efkmodel"),
        spec="models",
    ),
    FormatGroup(
        name="textures",
        label="format.textures",
        display=(".ol",),
        spec="textures",
    ),
    FormatGroup(
        name="images",
        label="format.images",
        display=(".mic",),
        spec="images",
    ),
    FormatGroup(
        name="texarr",
        label="format.texarr",
        display=(".texarr",),
        spec="texarr",
    ),
    FormatGroup(
        name="nbt",
        label="format.nbt",
        display=("itemnames.dat", "common", "prefs", "sd*"),
        spec="nbt",
    ),
)
