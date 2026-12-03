"""Inverse kinematics rig description.

The source formats do not store IK constraints. They only provide a skeleton
with helper bones (``*_elbow_helper``, ``*_knee_helper`` and similar). This
module detects common limb chains from bone names and hierarchy and builds a
portable description that can be applied by external tools, for example the
Blender add-on shipped in ``tools/blender``.
"""

import re
from collections.abc import Callable
from dataclasses import dataclass, field

import numpy as np

from .enums import SkeletonSpace
from .scene import ModelSkeleton, SkeletonBone


IK_SCHEMA = "scfile.ik/1"
"""Version of the IK sidecar document."""

type Vector3Tuple = tuple[float, float, float]


_SIDES = {
    "l": "left",
    "left": "left",
    "r": "right",
    "right": "right",
}

_ARM_EXCLUDES = {
    "elbow",
    "forearm",
    "hand",
    "helper",
    "inner",
    "lower",
    "lowerarm",
    "scaler",
    "shoulder",
    "weapon",
    "wpn",
    "wrist",
}

_LEG_EXCLUDES = {
    "ball",
    "calf",
    "foot",
    "helper",
    "knee",
    "lower",
    "lowerleg",
    "scaler",
    "shin",
    "toe",
    "weapon",
    "wpn",
}


def bone_tokens(name: str) -> tuple[str, ...]:
    """Split a bone name into lowercase tokens, including camelCase names."""

    spaced = re.sub(r"(?<=[a-z0-9])(?=[A-Z])", "_", name)
    return tuple(token for token in re.split(r"[^A-Za-z0-9]+", spaced.casefold()) if token)


def bone_side(name: str) -> str | None:
    """Resolve left/right side from a bone name."""

    for token in bone_tokens(name):
        if side := _SIDES.get(token):
            return side

    return None


def _is_upper_arm(name: str) -> bool:
    parts = bone_tokens(name)
    if not any(part in parts for part in ("arm", "upperarm")):
        return False
    return not any(part in parts for part in _ARM_EXCLUDES)


def _is_forearm(name: str) -> bool:
    parts = bone_tokens(name)
    return (
        "forearm" in parts
        or "lowerarm" in parts
        or ("lower" in parts and any(part in parts for part in ("arm", "upperarm")))
    )


def _is_upper_leg(name: str) -> bool:
    parts = bone_tokens(name)
    if not any(part in parts for part in ("leg", "upperleg", "thigh")):
        return False
    return not any(part in parts for part in _LEG_EXCLUDES)


def _is_calf(name: str) -> bool:
    parts = bone_tokens(name)
    return (
        "calf" in parts
        or "shin" in parts
        or ("lower" in parts and any(part in parts for part in ("leg", "lowerleg", "thigh", "upperleg")))
    )


def _is_hand(name: str) -> bool:
    parts = bone_tokens(name)
    return any(part in parts for part in ("hand", "palm", "wrist"))


def _is_foot(name: str) -> bool:
    parts = bone_tokens(name)
    return any(part in parts for part in ("ankle", "foot"))


def _is_scaler(name: str) -> bool:
    return "scaler" in bone_tokens(name)


def _is_elbow_helper(name: str) -> bool:
    parts = bone_tokens(name)
    return "elbow" in parts and "helper" in parts


def _is_knee_helper(name: str) -> bool:
    parts = bone_tokens(name)
    return "knee" in parts and "helper" in parts


@dataclass
class IkBone:
    """Bone entry stored in the sidecar document."""

    name: str
    parent: str | None

    head: Vector3Tuple = field(default_factory=lambda: (0.0, 0.0, 0.0))
    tail: Vector3Tuple = field(default_factory=lambda: (0.0, 0.0, 0.0))

    kind: str = "bone"

    def to_dict(self) -> dict[str, object]:
        return {
            "name": self.name,
            "parent": self.parent,
            "head": list(self.head),
            "tail": list(self.tail),
            "kind": self.kind,
        }


@dataclass
class IkTarget:
    """Point the IK chain should reach."""

    bone: str | None = None
    position: Vector3Tuple = field(default_factory=lambda: (0.0, 0.0, 0.0))

    def to_dict(self) -> dict[str, object]:
        return {
            "bone": self.bone,
            "position": list(self.position),
        }


@dataclass
class IkPole:
    """Pole target used to keep the chain plane stable."""

    bone: str | None = None
    position: Vector3Tuple = field(default_factory=lambda: (0.0, 0.0, 0.0))
    candidates: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, object]:
        return {
            "bone": self.bone,
            "position": list(self.position),
            "candidates": list(self.candidates),
        }


@dataclass
class IkChain:
    """One detected two-bone IK chain."""

    name: str
    kind: str
    side: str | None

    bones: list[str]
    ik_bone: str
    chain_count: int

    target: IkTarget
    pole: IkPole

    pole_angle: float | None = None
    use_stretch: bool = False

    def to_dict(self) -> dict[str, object]:
        return {
            "name": self.name,
            "kind": self.kind,
            "side": self.side,
            "bones": list(self.bones),
            "ik_bone": self.ik_bone,
            "chain_count": self.chain_count,
            "target": self.target.to_dict(),
            "pole": self.pole.to_dict(),
            "pole_angle": self.pole_angle,
            "use_stretch": self.use_stretch,
        }


@dataclass
class IkRig:
    """Full IK description for one skeleton."""

    source: str
    armature: str = "Armature"

    bones: list[IkBone] = field(default_factory=list)
    chains: list[IkChain] = field(default_factory=list)
    helpers: list[IkBone] = field(default_factory=list)

    def to_dict(self) -> dict[str, object]:
        return {
            "schema": IK_SCHEMA,
            "source": self.source,
            "armature": self.armature,
            "chains": [chain.to_dict() for chain in self.chains],
            "bones": [bone.to_dict() for bone in self.bones],
            "helpers": [helper.to_dict() for helper in self.helpers],
        }


def _vector(value: np.ndarray) -> Vector3Tuple:
    return (float(value[0]), float(value[1]), float(value[2]))


def _global_points(skeleton: ModelSkeleton) -> list[tuple[np.ndarray, np.ndarray]]:
    """Resolve bone heads and tails to global coordinates."""

    points: list[tuple[np.ndarray, np.ndarray]] = []

    for bone in skeleton.bones:
        if bone.is_root or bone.parent_id < 0 or bone.parent_id >= len(points):
            head = bone.position.copy()
            tail = bone.tail.copy()
        else:
            parent_head, _ = points[bone.parent_id]

            if skeleton.space is SkeletonSpace.LOCAL:
                head = parent_head + bone.position
                tail = parent_head + bone.tail
            else:
                head = bone.position.copy()
                tail = bone.tail.copy()

        points.append((head, tail))

    return points


def _parent(skeleton: ModelSkeleton, bone: SkeletonBone) -> SkeletonBone | None:
    if bone.is_root or bone.parent_id < 0 or bone.parent_id >= len(skeleton.bones):
        return None

    return skeleton.bones[bone.parent_id]


def _children(skeleton: ModelSkeleton) -> dict[int, list[int]]:
    result: dict[int, list[int]] = {}

    for index, bone in enumerate(skeleton.bones):
        if bone.is_root or bone.parent_id < 0 or bone.parent_id >= len(skeleton.bones):
            continue

        result.setdefault(bone.parent_id, []).append(index)

    return result


def _target_child(
    skeleton: ModelSkeleton,
    children: dict[int, list[int]],
    bone_id: int,
    predicate: Callable[[str], bool],
    *,
    allow_scaler: bool = False,
) -> int | None:
    child_ids = children.get(bone_id, ())

    for child_id in child_ids:
        if predicate(skeleton.bones[child_id].name):
            return child_id

    if allow_scaler:
        for child_id in child_ids:
            if _is_scaler(skeleton.bones[child_id].name):
                return child_id

    return None


def _pole_candidates(
    skeleton: ModelSkeleton,
    predicate: Callable[[str], bool],
    side: str | None,
) -> list[int]:
    candidates = [
        index
        for index, bone in enumerate(skeleton.bones)
        if predicate(bone.name) and (side is None or bone_side(bone.name) == side)
    ]

    return sorted(candidates, key=lambda index: ("inner" in bone_tokens(skeleton.bones[index].name), index))


def _chain(
    skeleton: ModelSkeleton,
    points: list[tuple[np.ndarray, np.ndarray]],
    children: dict[int, list[int]],
    lower_id: int,
    *,
    kind: str,
    pole_predicate: Callable[[str], bool],
    target_predicate: Callable[[str], bool],
    allow_scaler: bool,
) -> IkChain | None:
    lower = skeleton.bones[lower_id]

    upper = _parent(skeleton, lower)
    if upper is None:
        return None

    if kind == "arm" and not _is_upper_arm(upper.name):
        return None
    if kind == "leg" and not _is_upper_leg(upper.name):
        return None

    side = bone_side(lower.name) or bone_side(upper.name)

    target_id = _target_child(
        skeleton,
        children,
        lower_id,
        target_predicate,
        allow_scaler=allow_scaler,
    )

    if target_id is not None:
        target_bone = skeleton.bones[target_id]
        target = IkTarget(bone=target_bone.name, position=_vector(points[target_id][0]))
    else:
        target = IkTarget(position=_vector(points[lower_id][1]))

    pole_ids = _pole_candidates(skeleton, pole_predicate, side)
    pole_bone = skeleton.bones[pole_ids[0]] if pole_ids else None
    pole = IkPole(
        bone=pole_bone.name if pole_bone is not None else None,
        position=_vector(points[pole_ids[0]][0]) if pole_ids else _vector(points[lower_id][0]),
        candidates=[skeleton.bones[index].name for index in pole_ids],
    )

    suffix = side or lower.name
    return IkChain(
        name=f"{kind}.{suffix}",
        kind=kind,
        side=side,
        bones=[upper.name, lower.name],
        ik_bone=lower.name,
        chain_count=2,
        target=target,
        pole=pole,
    )


def _helpers(
    skeleton: ModelSkeleton,
    points: list[tuple[np.ndarray, np.ndarray]],
) -> list[IkBone]:
    result: list[IkBone] = []

    for index, bone in enumerate(skeleton.bones):
        parts = bone_tokens(bone.name)

        if "helper" in parts:
            kind = "helper"
        elif parts and parts[-1] == "end":
            kind = "attachment"
        else:
            continue

        parent = _parent(skeleton, bone)
        head, tail = points[index]

        result.append(
            IkBone(
                name=bone.name,
                parent=parent.name if parent is not None else None,
                head=_vector(head),
                tail=_vector(tail),
                kind=kind,
            )
        )

    return result


def build_ik_rig(
    skeleton: ModelSkeleton,
    source: str,
    *,
    armature: str = "Armature",
) -> IkRig:
    """Detect IK chains and build a serializable rig description."""

    points = _global_points(skeleton)
    children = _children(skeleton)

    bones: list[IkBone] = []

    for index, bone in enumerate(skeleton.bones):
        parent = _parent(skeleton, bone)
        bones.append(
            IkBone(
                name=bone.name,
                parent=parent.name if parent is not None else None,
                head=_vector(points[index][0]),
                tail=_vector(points[index][1]),
            )
        )

    chains: list[IkChain] = []
    seen: set[str] = set()

    for index, bone in enumerate(skeleton.bones):
        if _is_forearm(bone.name):
            chain = _chain(
                skeleton,
                points,
                children,
                index,
                kind="arm",
                pole_predicate=_is_elbow_helper,
                target_predicate=_is_hand,
                allow_scaler=True,
            )
        elif _is_calf(bone.name):
            chain = _chain(
                skeleton,
                points,
                children,
                index,
                kind="leg",
                pole_predicate=_is_knee_helper,
                target_predicate=_is_foot,
                allow_scaler=False,
            )
        else:
            continue

        if chain is None or chain.ik_bone in seen:
            continue

        seen.add(chain.ik_bone)
        chains.append(chain)

    return IkRig(
        source=source,
        armature=armature,
        bones=bones,
        chains=chains,
        helpers=_helpers(skeleton, points),
    )
