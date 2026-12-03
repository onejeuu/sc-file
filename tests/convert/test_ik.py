import json
from pathlib import Path

import numpy as np

from scfile.content import ModelContent
from scfile.content import models as S
from scfile.convert import ik, manual
from scfile.formats import GlbEncoder, McsbDecoder
from scfile.options import Options
from tests.fixtures import ASSETS


def _content() -> ModelContent:
    skeleton = S.ModelSkeleton(
        bones=[
            S.SkeletonBone(id=0, name="root"),
            S.SkeletonBone(
                id=1,
                name="l_arm",
                parent_id=0,
                position=np.array([0.0, 1.0, 0.0], dtype=np.float32),
            ),
            S.SkeletonBone(
                id=2,
                name="l_forearm",
                parent_id=1,
                position=np.array([0.0, 0.5, 0.0], dtype=np.float32),
            ),
            S.SkeletonBone(
                id=3,
                name="l_hand",
                parent_id=2,
                position=np.array([0.0, 0.1, 0.0], dtype=np.float32),
            ),
            S.SkeletonBone(
                id=4,
                name="l_elbow_helper",
                parent_id=1,
                position=np.array([0.0, 0.7, 0.1], dtype=np.float32),
            ),
        ]
    )
    return ModelContent(scene=S.ModelScene(skeleton=skeleton))


def test_export(tmp_path: Path) -> None:
    output = tmp_path / "model.glb"
    output.write_bytes(b"model")

    path = ik.export(output, _content(), Path("assets/model.mcsb"))

    assert path == tmp_path / "model.ik.json"
    document = json.loads(path.read_text(encoding="utf-8"))
    assert document["schema"] == S.IK_SCHEMA
    assert document["source"] == "model.mcsb"
    assert [chain["name"] for chain in document["chains"]] == ["arm.left"]


def test_export_skips_empty_skeleton(tmp_path: Path) -> None:
    output = tmp_path / "model.glb"
    output.write_bytes(b"model")

    assert ik.export(output, ModelContent(), Path("assets/model.mcsb")) is None
    assert not (tmp_path / "model.ik.json").exists()


def test_manual_writes_sidecar(tmp_path: Path) -> None:
    source = ASSETS / "formats/models/source/model_v15.mcsb"
    output = tmp_path / "model.glb"

    result = manual(McsbDecoder, GlbEncoder, source, output, Options(ik=True))

    assert result == output
    sidecar = tmp_path / "model.ik.json"
    assert sidecar.exists()
    assert json.loads(sidecar.read_text(encoding="utf-8"))["source"] == source.name


def test_manual_without_sidecar(tmp_path: Path) -> None:
    source = ASSETS / "formats/models/source/model_v15.mcsb"
    output = tmp_path / "model.glb"

    manual(McsbDecoder, GlbEncoder, source, output, Options(skeleton=True))

    assert not (tmp_path / "model.ik.json").exists()
