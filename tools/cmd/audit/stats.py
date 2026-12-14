import csv
from collections.abc import Iterable
from pathlib import Path
from typing import Any, TextIO

from scfile import content as C
from scfile.content.models import Feature
from scfile.content.textures import CubemapTexture, DefaultTexture
from scfile.formats.ol.enums import TextureKind
from tools.cmd.audit import schemas


TABLES = {
    schemas.Model: "models.csv",
    schemas.Mesh: "meshes.csv",
    schemas.Bone: "bones.csv",
    schemas.Animation: "animations.csv",
    schemas.Texture: "textures.csv",
    schemas.Image: "images.csv",
    schemas.Lang: "lang.csv",
    schemas.Hashmap: "hashmap.csv",
    schemas.Sign: "sign.csv",
    schemas.Pack: "pack.csv",
    schemas.Arms: "animate.arms.csv",
    schemas.Face: "animate.face.csv",
    schemas.Body: "animate.body.csv",
}
FORMATS_CSV = "formats.csv"
FILES = (*TABLES.values(), FORMATS_CSV)


def records(
    root: Path,
    source: Path,
    content: C.BaseContent,
    animation: bool,
) -> list[schemas.Record]:
    path = source.relative_to(root).as_posix()

    match content:
        case C.ModelContent():
            return _model(path, content, source.stat().st_size, animation)

        case C.TextureContent():
            return _texture(path, content, source.stat().st_size)

        case C.ImageContent():
            return [
                schemas.Image(
                    path=path,
                    filesize=len(content.image),
                    width=content.width,
                    height=content.height,
                    bit_depth=content.bit_depth,
                )
            ]

        case C.DocumentContent():
            return _document(path, content, source.stat().st_size, source.suffix.lower())

        case _:
            return []


def _document(
    path: str,
    content: C.DocumentContent,
    filesize: int,
    suffix: str,
) -> list[schemas.Record]:
    match suffix, content.value:
        case ".lang", dict() as values:
            return [schemas.Lang(path=path, filesize=filesize, entries=len(values))]

        case ".map", dict() as values:
            return [schemas.Hashmap(path=path, filesize=filesize, entries=len(values))]

        case ".sign", {"version": int() as version, "textures": list() as textures}:
            mipmaps = 0
            for texture in textures:
                match texture:
                    case {"mipmaps": list() as values}:
                        mipmaps += len(values)

            return [
                schemas.Sign(path=path, filesize=filesize, version=version, textures=len(textures), mipmaps=mipmaps)
            ]

        case ".pack", {"models": list() as models}:
            return [schemas.Pack(path=path, filesize=filesize, models=len(models))]

        case _:
            return []


def _model(
    path: str,
    content: C.ModelContent,
    filesize: int,
    animation: bool,
) -> list[schemas.Record]:
    meta = content.meta
    flags = meta.flags
    scene = content.scene
    scale = content.scene.scale

    meshes = [
        schemas.Mesh(
            path=path,
            idx=index,
            name=mesh.name,
            material=mesh.material,
            vertices=len(mesh.vertices),
            polygons=len(mesh.polygons),
            quads=mesh.polygon_quads,
            max_influences=mesh.max_influences if animation else "-",
        )
        for index, mesh in enumerate(scene.meshes)
    ]

    bones = [
        schemas.Bone(
            path=path,
            idx=bone.id,
            name=bone.name,
            parent_idx=bone.parent_id,
        )
        for bone in scene.skeleton.bones
    ]

    animations = [
        schemas.Animation(
            path=path,
            idx=index,
            name=clip.name,
            frames=clip.frames,
            rate=round(clip.rate, 3),
        )
        for index, clip in enumerate(scene.animation.clips)
    ]

    model = schemas.Model(
        path=path,
        filesize=filesize,
        version=meta.version,
        meshes=len(meshes),
        vertices=scene.total_vertices,
        polygons=scene.total_polygons,
        bones=len(bones) if animation else "-",
        clips=len(animations) if animation else "-",
        frames=sum(clip.frames for clip in animations) if animation else "-",
        skeleton=bool(flags.get(Feature.SKELETON)),
        uv=bool(flags.get(Feature.UV)),
        uv2=bool(flags.get(Feature.UV2)),
        normals=bool(flags.get(Feature.NORMALS)),
        tangents=bool(flags.get(Feature.TANGENTS)),
        colors=bool(flags.get(Feature.COLORS)),
        scale=scale.position,
        scale_uv=scale.uv,
        scale_uv2=scale.uv2,
    )

    if animation:
        return [model, *meshes, *bones, *animations]

    return [model, *meshes]


def _texture(
    path: str,
    content: C.TextureContent,
    filesize: int,
) -> list[schemas.Record]:
    match content.texture:
        case DefaultTexture() as texture:
            kind = TextureKind.DEFAULT.name
            faces = 1

        case CubemapTexture() as texture:
            kind = TextureKind.CUBEMAP.name
            faces = len(texture.faces)

        case _:
            return []

    return [
        schemas.Texture(
            path=path,
            filesize=filesize,
            fourcc=content.fourcc.decode(errors="replace"),
            width=content.width,
            height=content.height,
            kind=kind,
            mipmaps=content.meta.mipmap_count,
            faces=faces,
            path_hash=content.meta.path_hash.decode(errors="replace"),
        )
    ]


class Writer:
    def __init__(self, path: Path):
        self.path = path
        self._files: list[TextIO] = []
        self._writers: dict[type, Any] = {}

    def __enter__(self):
        return self

    def __exit__(self, *args):
        for file in self._files:
            file.close()

    def write(self, records: list[schemas.Record]) -> None:
        for record in records:
            table = type(record)
            writer = self._writers.get(table)

            if writer is None:
                file = (self.path / TABLES[table]).open("w", newline="", encoding="utf-8")
                writer = csv.writer(file)
                writer.writerow(record._fields)
                self._files.append(file)
                self._writers[table] = writer

            writer.writerow(record)

    def formats(self, rows: Iterable[tuple[str, int, int, int]]) -> None:
        with (self.path / FORMATS_CSV).open("w", newline="", encoding="utf-8") as file:
            writer = csv.writer(file)
            writer.writerow(("format", "files", "checked", "errors"))

            writer.writerows(rows)
