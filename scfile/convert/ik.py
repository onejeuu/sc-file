"""IK sidecar export."""

import json
from pathlib import Path

from scfile import types
from scfile.content import ModelContent
from scfile.content.models import build_ik_rig

from . import paths


def sidecar(output: Path) -> Path:
    """Return the IK document path for a converted model."""

    return output.with_name(f"{output.stem}.ik.json")


def export(
    output: types.ResultPath,
    content: ModelContent,
    source: types.SourceLike,
) -> types.ResultPath:
    """
    Write an IK rig description next to a converted model.

    Args:
        output: Path of the encoded model.
        content: Decoded model content.
        source: Original source file path.

    Returns:
        Path of the written sidecar document.
    """

    if output is None:
        return None

    skeleton = content.scene.skeleton
    if not skeleton.bones:
        return None

    rig = build_ik_rig(skeleton, Path(source).name)
    path = sidecar(Path(output))

    with paths.stage(path) as tmp:
        tmp.write_text(
            json.dumps(rig.to_dict(), indent=2, ensure_ascii=False) + "\n",
            encoding="utf-8",
        )

    return path
