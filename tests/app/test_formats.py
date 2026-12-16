from scfile.app.formats import CONVERT_FORMATS, FORMAT_SPECS
from scfile.enums import FileFormat
from scfile.formats import registry


def test_convert_formats() -> None:
    assert len(CONVERT_FORMATS) == len(set(CONVERT_FORMATS))
    assert FileFormat.MDAT not in CONVERT_FORMATS
    assert FileFormat.MCSA in CONVERT_FORMATS
    assert FileFormat.MCSB in CONVERT_FORMATS
    assert FileFormat.MCVD in CONVERT_FORMATS
    assert all(registry.decoders[fmt].convertible for fmt in CONVERT_FORMATS)
    assert (FileFormat.MDAT, FileFormat.MCA) in registry.conversions


def test_format_spec_order() -> None:
    assert tuple(FORMAT_SPECS) == (
        "models",
        "textures",
        "images",
        "texarr",
        "nbt",
        "animate",
        "maptiles",
        "mapcache",
    )
