from scfile import exceptions
from scfile.enums import HandlerState


def test_exception_smoke() -> None:
    _ = (
        exceptions.ScFileException("smoke"),
        exceptions.HandlerStateError("decode", HandlerState.FAILED),
        exceptions.FileError("smoke"),
        exceptions.FileNotFound("resource.mcsb"),
        exceptions.EmptyFileError("resource.mcsb"),
        exceptions.UnknownFormatError("resource.mcsb", "unknown"),
        exceptions.DecodingError("smoke"),
        exceptions.ModelVersionError(15),
        exceptions.TextureFormatError(b"DXT0"),
        exceptions.TextureKindError(7),
        exceptions.MdatVersionError(1),
        exceptions.SignatureMismatchError(b"BAD", b"MIC"),
        exceptions.BinaryStructureError(),
        exceptions.SafetyLimitError("vertices", 2_000_000, 1_000_000),
        exceptions.EncodingError("smoke"),
        exceptions.BlockMappingError("smoke"),
        exceptions.ConversionError("smoke"),
        exceptions.AnimationError("smoke"),
        exceptions.RegistryError("smoke"),
        exceptions.RegionError("smoke"),
        exceptions.MergeInterrupted(),
    )
