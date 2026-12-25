"""Format handlers catalog."""

from . import (
    dds,
    efkmodel,
    fbx,
    glb,
    hashmap,
    json,
    lang,
    mca,
    mcal,
    mcsa,
    mcsb,
    mcvd,
    mdat,
    mic,
    nbt,
    obj,
    ol,
    png,
    properties,
    sign,
    texarr,
    torrent,
    zip,
    pack,
)
from .dds import DdsEncoder
from .efkmodel import EfkmodelDecoder
from .fbx import FbxEncoder
from .glb import GlbEncoder
from .hashmap import HashmapDecoder
from .json import JsonEncoder
from .lang import LangDecoder
from .mca import McaEncoder
from .mcal import McalDecoder
from .mcsa import McsaDecoder
from .mcsb import McsbDecoder
from .mcvd import McvdDecoder
from .mdat import MdatDecoder
from .mic import MicDecoder
from .nbt import NbtDecoder
from .obj import ObjEncoder
from .ol import OlDecoder
from .png import PngEncoder
from .properties import PropertiesDecoder
from .sign import SignDecoder
from .texarr import TexarrDecoder
from .torrent import TorrentDecoder
from .zip import ZipEncoder
from .pack import PackDecoder
from .registry import Registry

from scfile.enums import FileFormat


registry = Registry(
    decoders=(
        EfkmodelDecoder,
        HashmapDecoder,
        LangDecoder,
        McalDecoder,
        McsaDecoder,
        McsbDecoder,
        McvdDecoder,
        MdatDecoder,
        MicDecoder,
        NbtDecoder,
        OlDecoder,
        PackDecoder,
        PropertiesDecoder,
        SignDecoder,
        TexarrDecoder,
        TorrentDecoder,
    ),
    encoders=(
        DdsEncoder,
        FbxEncoder,
        GlbEncoder,
        JsonEncoder,
        McaEncoder,
        ObjEncoder,
        PngEncoder,
        ZipEncoder,
    ),
    aliases={FileFormat.NBT: nbt.SUPPORTED_FILENAMES},
)


__all__ = (
    "dds",
    "efkmodel",
    "fbx",
    "glb",
    "hashmap",
    "json",
    "lang",
    "mca",
    "mcal",
    "mcsa",
    "mcsb",
    "mcvd",
    "mdat",
    "mic",
    "nbt",
    "obj",
    "ol",
    "pack",
    "png",
    "properties",
    "sign",
    "texarr",
    "torrent",
    "zip",
    "DdsEncoder",
    "EfkmodelDecoder",
    "FbxEncoder",
    "GlbEncoder",
    "HashmapDecoder",
    "JsonEncoder",
    "LangDecoder",
    "McaEncoder",
    "McalDecoder",
    "McsaDecoder",
    "McsbDecoder",
    "McvdDecoder",
    "MdatDecoder",
    "MicDecoder",
    "NbtDecoder",
    "ObjEncoder",
    "OlDecoder",
    "PackDecoder",
    "PngEncoder",
    "PropertiesDecoder",
    "SignDecoder",
    "TexarrDecoder",
    "TorrentDecoder",
    "ZipEncoder",
    "registry",
)
