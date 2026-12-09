from typing import override

import numpy as np

from scfile import exceptions
from scfile.content import models as S
from scfile.core import ModelDecoder
from scfile.enums import ByteOrder, F, FileFormat
from scfile.enums import SafetyLimit as Limit
from scfile.io.models import ModelReader

from .versions import SUPPORTED_VERSIONS, Version


VERTEX_DTYPES: dict[Version, np.dtype] = {
    5: np.dtype(
        [
            ("position", "<f4", 3),
            ("normal", "<f4", 3),
            ("binormal", "<f4", 3),
            ("tangent", "<f4", 3),
            ("uv1", "<f4", 2),
            ("color", "u1", 4),
        ]
    ),
    6: np.dtype(
        [
            ("position", "<f4", 3),
            ("normal", "<f4", 3),
            ("binormal", "<f4", 3),
            ("tangent", "<f4", 3),
            ("uv1", "<f4", 2),
            ("uv2", "<f4", 2),
            ("color", "u1", 4),
        ]
    ),
}


class EfkmodelDecoder(ModelDecoder[ModelReader]):
    format = FileFormat.EFKMODEL
    order = ByteOrder.LITTLE

    io_factory = ModelReader
    features = (
        S.Feature.UV,
        S.Feature.UV2,
        S.Feature.NORMALS,
        S.Feature.TANGENTS,
        S.Feature.COLORS,
    )

    @override
    def _parse(self):
        version = self.io.value(F.U32)
        if version not in SUPPORTED_VERSIONS:
            raise exceptions.ModelVersionError(version, location=self.io.location)

        self.data.meta.version = version
        self.io.value(F.F32)
        self.io.value(F.I32)
        frames = self.io.count(F.I32, Limit.MESHES)
        self.data.meta.counts.meshes = frames

        mesh = S.ModelMesh()

        vertex_dtype = VERTEX_DTYPES[version]
        vertices = self.io.count(F.I32, Limit.VERTICES)
        data = np.frombuffer(self.io.read_exact(vertices * vertex_dtype.itemsize), dtype=vertex_dtype)
        mesh.vertices = data["position"].copy()
        mesh.normals = data["normal"].copy()
        mesh.uv1 = data["uv1"].copy()
        mesh.colors = data["color"].copy()

        if version >= 6:
            mesh.uv2 = data["uv2"].copy()

        tangent = data["tangent"]
        bitangent = data["binormal"]
        handedness = np.einsum("ij,ij->i", np.cross(mesh.normals, tangent), bitangent)
        mesh.tangents = np.column_stack((tangent, np.where(handedness < 0.0, -1.0, 1.0))).astype(F.F32)

        polygons = self.io.count(F.I32, Limit.POLYGONS)
        indices = self.io.array(F.I32, polygons * 3)
        if np.any(indices < 0) or np.any(indices >= vertices):
            raise exceptions.BinaryStructureError(location=self.io.location, offset=self.io.tell())

        mesh.polygons = indices.astype(F.U32).reshape(-1, 3)

        self.data.scene.meshes.append(mesh)
