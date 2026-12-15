"""Detect IK chains from an imported Blender armature.

STALCRAFT models do not store IK constraints, only a skeleton with helper bones
(``*_elbow_helper``, ``*_knee_helper`` and similar). This module classifies the
bones by name and hierarchy, finds the limb, torso and jiggle chains, and builds
the same document the rig operators consume. Everything happens inside Blender,
using the imported armature and the ``tail`` value scfile writes to the glTF
``extras``.
"""

from __future__ import annotations

import math
import re
from collections.abc import Callable
from dataclasses import dataclass, field

import bpy
from mathutils import Vector


IK_SCHEMA = "scfile.ik/3"
"""Version of the internal rig document."""

IK_SCHEMA_V1 = "scfile.ik/1"
"""Oldest document version, still accepted by readers."""

IK_SCHEMA_V2 = "scfile.ik/2"
"""Previous document version, still accepted by readers."""


@dataclass
class SkeletonBone:
    """Minimal bone view used by the detector."""

    name: str
    parent_id: int = -1
    position: Vector = field(default_factory=lambda: Vector((0.0, 0.0, 0.0)))
    tail: Vector = field(default_factory=lambda: Vector((0.0, 0.0, 0.0)))

    @property
    def is_root(self) -> bool:
        return self.parent_id < 0


@dataclass
class ModelSkeleton:
    """Minimal skeleton view used by the detector."""

    bones: list[SkeletonBone] = field(default_factory=list)


type Vector3Tuple = tuple[float, float, float]


_SIDES = {
    "l": "left",
    "left": "left",
    "r": "right",
    "right": "right",
}

_ARM_EXCLUDES = {
    "carpal",
    "claw",
    "elbow",
    "forearm",
    "hand",
    "helper",
    "inner",
    "lower",
    "lowerarm",
    "metacarpal",
    "paw",
    "scaler",
    "shoulder",
    "ulna",
    "ulha",
    "weapon",
    "wpn",
    "wrist",
}

_LEG_EXCLUDES = {
    "ball",
    "calf",
    "claw",
    "fibula",
    "foot",
    "foreleg",
    "helper",
    "knee",
    "lower",
    "lowerleg",
    "metatarsal",
    "paw",
    "scaler",
    "shin",
    "tarsal",
    "toe",
    "weapon",
    "wpn",
}

# Creature rigs use anatomical names instead of ``upperarm``/``calf``.  The
# token sets below map the variants found in STALCRAFT mob skeletons (dogs,
# boars, bloodsuckers, giants, ...) onto the same upper/lower/target roles.
_UPPER_ARM_TOKENS = {"arm", "upperarm", "uparm", "humerus"}
_LOWER_ARM_TOKENS = {"forearm", "lowerarm", "ulna", "ulha"}
_UPPER_LEG_TOKENS = {"leg", "upperleg", "upleg", "thigh", "femur", "innerleg", "haunch"}
_LOWER_LEG_TOKENS = {"calf", "shin", "lowerleg", "foreleg", "fibula"}
_HAND_TOKENS = {"hand", "palm", "wrist", "carpal", "metacarpal", "paw", "claw", "hoof"}
_FOOT_TOKENS = {"foot", "ankle", "tarsal", "metatarsal", "hock", "paw", "claw", "hoof"}
_JOINT_TOKENS = {"knee", "elbow"}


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
    if not any(part in _UPPER_ARM_TOKENS for part in parts):
        return False
    return not any(part in parts for part in _ARM_EXCLUDES)


def _is_forearm(name: str) -> bool:
    parts = bone_tokens(name)
    return any(part in _LOWER_ARM_TOKENS for part in parts) or (
        "lower" in parts and any(part in parts for part in ("arm", "upperarm", "uparm"))
    )


def _is_upper_leg(name: str) -> bool:
    parts = bone_tokens(name)
    if not any(part in _UPPER_LEG_TOKENS for part in parts):
        return False
    return not any(part in parts for part in _LEG_EXCLUDES)


def _is_lower_leg(name: str) -> bool:
    parts = bone_tokens(name)
    return any(part in _LOWER_LEG_TOKENS for part in parts) or (
        "lower" in parts and any(part in parts for part in ("leg", "lowerleg", "thigh", "upperleg"))
    )


def _is_knee(name: str) -> bool:
    parts = bone_tokens(name)
    return "knee" in parts and "helper" not in parts


def _is_calf(name: str) -> bool:
    return _is_lower_leg(name) or _is_knee(name)


def _is_joint(name: str) -> bool:
    """Bone that can sit between the two real limb segments and is skipped."""

    parts = bone_tokens(name)
    return "helper" not in parts and any(part in _JOINT_TOKENS for part in parts)


def _is_hand(name: str) -> bool:
    parts = bone_tokens(name)
    return any(part in _HAND_TOKENS for part in parts)


def _is_foot(name: str) -> bool:
    parts = bone_tokens(name)
    return any(part in _FOOT_TOKENS for part in parts)


def _is_scaler(name: str) -> bool:
    return "scaler" in bone_tokens(name)


_JIGGLE_TOKENS = {"jiggle", "cluster", "clustel", "veil"}


def _is_jiggle(name: str) -> bool:
    return any(token in _JIGGLE_TOKENS for token in bone_tokens(name))


def _is_elbow_helper(name: str) -> bool:
    parts = bone_tokens(name)
    return "elbow" in parts and "helper" in parts


def _is_knee_helper(name: str) -> bool:
    parts = bone_tokens(name)
    return "knee" in parts and "helper" in parts


def _is_pelvis(name: str) -> bool:
    parts = bone_tokens(name)
    return any(part in parts for part in ("pelvic", "pelvis", "hip", "hips"))


def _is_spine(name: str) -> bool:
    return "spine" in bone_tokens(name)


def _is_chest(name: str) -> bool:
    parts = bone_tokens(name)
    return any(part in parts for part in ("breast", "chest", "ribcage", "torso"))


def _is_neck(name: str) -> bool:
    return "neck" in bone_tokens(name)


def _pelvis_name(skeleton: ModelSkeleton) -> str | None:
    """Return the hip bone a pelvis control should drive.

    STALCRAFT rigs use ``pelvic -> pelvic_0``; the short ``pelvic`` connects the
    root to the actual hip, so the control drives ``pelvic_0``.
    """

    names = {bone.name for bone in skeleton.bones}

    for candidate in ("pelvic_0", "pelvis_0"):
        if candidate in names:
            return candidate

    for candidate in ("pelvic", "pelvis", "hips", "hip"):
        if candidate in names:
            return candidate

    for bone in skeleton.bones:
        if _is_pelvis(bone.name):
            return bone.name

    return None


def _spine_chain(
    skeleton: ModelSkeleton,
    points: list[tuple[Vector, Vector]],
    children: dict[int, list[int]],
) -> IkChain | None:
    """Build a two-bone IK chain for the torso (spine + chest)."""

    chest_id = next((index for index, bone in enumerate(skeleton.bones) if _is_chest(bone.name)), None)

    if chest_id is None:
        # Creature rigs have no ``breast``/``chest`` bone: the last spine bone
        # before the neck acts as the chest (``spine_1 -> neck`` and similar).
        for index, bone in enumerate(skeleton.bones):
            if not _is_spine(bone.name):
                continue
            if _target_child(skeleton, children, index, _is_neck) is None:
                continue
            upper = _parent(skeleton, bone)
            if upper is not None and _is_spine(upper.name):
                chest_id = index
                break

    if chest_id is None:
        return None

    chest = skeleton.bones[chest_id]
    upper = _parent(skeleton, chest)

    if upper is None or not _is_spine(upper.name):
        return None

    target_id = _target_child(skeleton, children, chest_id, _is_neck)

    if target_id is not None:
        target = IkTarget(bone=skeleton.bones[target_id].name, position=_vector(points[target_id][0]))
    else:
        target = IkTarget(position=_vector(points[chest_id][1]))

    # There is no spine helper in the source rig. The add-on synthesises a pole
    # in front of the chest, so the stored position is only a fallback hint.
    pole = IkPole(bone=None, position=_vector(points[chest_id][0]))
    anchor = _parent(skeleton, upper)

    return IkChain(
        name="spine",
        kind="spine",
        side=None,
        bones=[upper.name, chest.name],
        ik_bone=chest.name,
        chain_count=2,
        target=target,
        pole=pole,
        anchor=anchor.name if anchor is not None else None,
    )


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

    anchor: str | None = None
    """Bone that owns the chain (shoulder, pelvis). Controls follow it."""

    def to_dict(self) -> dict[str, object]:
        return {
            "name": self.name,
            "kind": self.kind,
            "side": self.side,
            "bones": list(self.bones),
            "ik_bone": self.ik_bone,
            "chain_count": self.chain_count,
            "anchor": self.anchor,
            "target": self.target.to_dict(),
            "pole": self.pole.to_dict(),
            "pole_angle": self.pole_angle,
            "use_stretch": self.use_stretch,
        }


@dataclass
class IkJiggle:
    """A secondary-motion (jiggle) bone chain.

    The source formats only store the bones and their hierarchy; spring,
    damping and gravity values are not present in the model. This entry groups
    the ``*jiggle*`` bones so an external tool can attach its own physics
    settings to the detected chain.
    """

    name: str
    """Chain name without the ``_start``/``_jnt`` suffix."""

    start: str
    """Root bone of the jiggle subtree."""

    anchor: str | None
    """Non-jiggle parent the chain hangs from (for example ``pelvic_0``)."""

    side: str | None
    bones: list[str]

    kind: str = "chain"
    """``chain`` for multi-bone chains, ``single`` for isolated joints."""

    length: float = 0.0
    """Longest root-to-tip distance in the subtree, in model units."""

    def to_dict(self) -> dict[str, object]:
        return {
            "name": self.name,
            "start": self.start,
            "anchor": self.anchor,
            "side": self.side,
            "kind": self.kind,
            "length": self.length,
            "bones": list(self.bones),
        }


@dataclass
class IkRig:
    """Full IK description for one skeleton."""

    source: str
    armature: str = "Armature"

    bones: list[IkBone] = field(default_factory=list)
    chains: list[IkChain] = field(default_factory=list)
    helpers: list[IkBone] = field(default_factory=list)
    jiggle: list[IkJiggle] = field(default_factory=list)

    pelvis: str | None = None
    """Hip bone driven by the pelvis control (``pelvic_0``)."""

    def to_dict(self) -> dict[str, object]:
        return {
            "schema": IK_SCHEMA,
            "source": self.source,
            "armature": self.armature,
            "pelvis": self.pelvis,
            "chains": [chain.to_dict() for chain in self.chains],
            "bones": [bone.to_dict() for bone in self.bones],
            "helpers": [helper.to_dict() for helper in self.helpers],
            "jiggle": [jiggle.to_dict() for jiggle in self.jiggle],
        }


def _vector(value: Vector) -> Vector3Tuple:
    return (float(value[0]), float(value[1]), float(value[2]))


def _global_points(skeleton: ModelSkeleton) -> list[tuple[Vector, Vector]]:
    """Resolve bone heads and tails to global coordinates."""

    points: list[tuple[Vector, Vector]] = []

    for bone in skeleton.bones:
        # Imported Blender bones already store global armature-space heads and
        # tails as offsets, so no hierarchy walk is needed here.
        head = bone.position.copy()
        tail = head + bone.tail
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


def _target_descendant(
    skeleton: ModelSkeleton,
    children: dict[int, list[int]],
    bone_id: int,
    predicate: Callable[[str], bool],
    max_depth: int = 2,
) -> int | None:
    """Find a hand/foot target below ``bone_id``, skipping link bones."""

    frontier = [bone_id]
    seen: set[int] = set()

    for _ in range(max_depth):
        next_frontier: list[int] = []

        for node in frontier:
            for child_id in children.get(node, ()):
                if child_id in seen:
                    continue

                seen.add(child_id)

                if predicate(skeleton.bones[child_id].name):
                    return child_id

                next_frontier.append(child_id)

        frontier = next_frontier

    return None


def _upper_limb(
    skeleton: ModelSkeleton,
    lower: SkeletonBone,
    predicate: Callable[[str], bool],
) -> SkeletonBone | None:
    """Return the upper limb segment, skipping an intermediate knee/elbow bone."""

    node = _parent(skeleton, lower)
    hops = 0

    while node is not None and hops < 3:
        if predicate(node.name):
            return node

        if not _is_joint(node.name):
            return None

        node = _parent(skeleton, node)
        hops += 1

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
    points: list[tuple[Vector, Vector]],
    children: dict[int, list[int]],
    lower_id: int,
    *,
    kind: str,
    pole_predicate: Callable[[str], bool],
    target_predicate: Callable[[str], bool],
    allow_scaler: bool,
) -> IkChain | None:
    lower = skeleton.bones[lower_id]

    predicate = _is_upper_arm if kind == "arm" else _is_upper_leg
    upper = _upper_limb(skeleton, lower, predicate)

    if upper is None:
        return None

    side = bone_side(lower.name) or bone_side(upper.name)

    target_id = _target_child(
        skeleton,
        children,
        lower_id,
        target_predicate,
        allow_scaler=allow_scaler,
    )

    if target_id is None:
        target_id = _target_descendant(skeleton, children, lower_id, target_predicate)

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

    anchor = _parent(skeleton, upper)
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
        anchor=anchor.name if anchor is not None else None,
    )


def _helpers(
    skeleton: ModelSkeleton,
    points: list[tuple[Vector, Vector]],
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


def _jiggle_name(start: str) -> str:
    """Strip the physics suffix from a jiggle root bone name."""

    for suffix in ("_start", "_jnt"):
        if start.endswith(suffix):
            return start[: -len(suffix)]

    return start


def _jiggle_length(
    points: list[tuple[Vector, Vector]],
    skeleton: ModelSkeleton,
    children: dict[int, list[int]],
    root_id: int,
) -> float:
    """Return the longest root-to-tip path through a jiggle subtree."""

    longest = 0.0
    stack = [(root_id, 0.0)]

    while stack:
        node_id, distance = stack.pop()
        longest = max(longest, distance)

        for child_id in children.get(node_id, ()):
            if not _is_jiggle(skeleton.bones[child_id].name):
                continue

            step = (points[child_id][0] - points[node_id][0]).length
            stack.append((child_id, distance + step))

    return longest


def _jiggle_chains(
    skeleton: ModelSkeleton,
    points: list[tuple[Vector, Vector]],
    children: dict[int, list[int]],
) -> list[IkJiggle]:
    """Group ``*jiggle*`` bones into secondary-motion chains.

    The model does not store spring parameters, only the bones. Each jiggle
    root (a jiggle bone whose parent is not a jiggle bone) becomes one entry
    containing every jiggle bone below it, ordered parent-first.
    """

    result: list[IkJiggle] = []

    for root_id, bone in enumerate(skeleton.bones):
        if not _is_jiggle(bone.name):
            continue

        parent = _parent(skeleton, bone)

        if parent is not None and _is_jiggle(parent.name):
            continue

        order: list[int] = []
        stack = [root_id]

        while stack:
            node_id = stack.pop()
            order.append(node_id)
            stack.extend(
                reversed(
                    [child_id for child_id in children.get(node_id, ()) if _is_jiggle(skeleton.bones[child_id].name)]
                )
            )

        names = [skeleton.bones[node_id].name for node_id in order]
        sides = {resolved for name in names if (resolved := bone_side(name)) is not None}
        side = bone_side(bone.name)
        if side is None and len(sides) == 1:
            side = next(iter(sides))
        elif len(sides) > 1:
            side = None

        result.append(
            IkJiggle(
                name=_jiggle_name(bone.name),
                start=bone.name,
                anchor=parent.name if parent is not None else None,
                side=side,
                bones=names,
                kind="single" if len(names) == 1 else "chain",
                length=_jiggle_length(points, skeleton, children, root_id),
            )
        )

    return result


def _branch_chain(
    skeleton: ModelSkeleton,
    children: dict[int, list[int]],
    leaf_id: int,
) -> list[int]:
    """Return the unbranched path from a leaf up to the first branch point."""

    chain = [leaf_id]
    node_id = leaf_id

    while True:
        bone = skeleton.bones[node_id]
        parent = _parent(skeleton, bone)

        if parent is None:
            break

        parent_id = bone.parent_id

        if len(children.get(parent_id, ())) != 1:
            break

        chain.append(parent_id)
        node_id = parent_id

    chain.reverse()
    return chain


def _mirror_pair(
    skeleton: ModelSkeleton,
    points: list[tuple[Vector, Vector]],
    first: list[int],
    second: list[int],
    tolerance: float = 0.25,
) -> bool:
    """Check whether two limb chains mirror each other across the side axis."""

    head_a = points[first[0]][0]
    head_b = points[second[0]][0]

    if head_a[0] * head_b[0] >= 0:
        return False

    if abs(abs(head_a[0]) - abs(head_b[0])) > tolerance:
        return False

    return math.hypot(head_a[1] - head_b[1], head_a[2] - head_b[2]) <= tolerance


def _geometric_chains(
    skeleton: ModelSkeleton,
    points: list[tuple[Vector, Vector]],
    children: dict[int, list[int]],
) -> list[IkChain]:
    """Detect mirrored four-bone limbs on rigs whose bones are named ``jointN``.

    Boars and some bosses ship skeletons without semantic bone names.  Their
    legs are the only unbranched four-bone chains that come in left/right
    mirrored pairs, which separates them from the centred spine and tail.
    """

    leaves = [index for index in range(len(skeleton.bones)) if not children.get(index)]
    candidates: list[list[int]] = []

    for leaf_id in leaves:
        chain = _branch_chain(skeleton, children, leaf_id)
        if len(chain) >= 4:
            candidates.append(chain[-4:])

    result: list[IkChain] = []
    used: set[int] = set()

    for first_index, first in enumerate(candidates):
        if first_index in used:
            continue

        for second_index in range(first_index + 1, len(candidates)):
            if second_index in used:
                continue

            second = candidates[second_index]

            if not _mirror_pair(skeleton, points, first, second):
                continue

            used.add(first_index)
            used.add(second_index)
            result.extend(_geometric_side(skeleton, points, first, second))
            break

    return result


def _geometric_side(
    skeleton: ModelSkeleton,
    points: list[tuple[Vector, Vector]],
    first: list[int],
    second: list[int],
) -> list[IkChain]:
    """Build the left and right chains for one mirrored limb pair."""

    result: list[IkChain] = []

    for chain_ids in (first, second):
        upper_id, lower_id, target_id = chain_ids[0], chain_ids[1], chain_ids[2]
        upper = skeleton.bones[upper_id]
        lower = skeleton.bones[lower_id]
        target = skeleton.bones[target_id]

        side = bone_side(upper.name)
        if side is None:
            side = "left" if points[upper_id][0][0] < 0 else "right"

        anchor = _parent(skeleton, upper)

        result.append(
            IkChain(
                name=f"leg.{side}",
                kind="leg",
                side=side,
                bones=[upper.name, lower.name],
                ik_bone=lower.name,
                chain_count=2,
                target=IkTarget(bone=target.name, position=_vector(points[target_id][0])),
                pole=IkPole(bone=None, position=_vector(points[lower_id][0])),
                anchor=anchor.name if anchor is not None else None,
            )
        )

    return result


def _unique_chain_names(chains: list[IkChain]) -> None:
    """Make chain names unique when a rig has several limbs on one side."""

    counts: dict[str, int] = {}

    for chain in chains:
        base = chain.name
        counts[base] = counts.get(base, 0) + 1

        if counts[base] > 1:
            chain.name = f"{base}.{counts[base]}"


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
                kind="jiggle" if _is_jiggle(bone.name) else "bone",
            )
        )

    chains: list[IkChain] = []
    seen: set[str] = set()

    # Prefer an explicit shin/calf/fibula bone over a plain ``knee`` joint, so
    # rigs like ``thigh -> knee -> calf -> foot`` chain thigh with calf.
    has_explicit_lower_leg = any(_is_lower_leg(bone.name) for bone in skeleton.bones)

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
            if has_explicit_lower_leg and _is_knee(bone.name):
                continue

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

    if not any(chain.kind in ("arm", "leg") for chain in chains):
        for chain in _geometric_chains(skeleton, points, children):
            if chain.ik_bone in seen:
                continue
            seen.add(chain.ik_bone)
            chains.append(chain)

    spine = _spine_chain(skeleton, points, children)

    if spine is not None and spine.ik_bone not in seen:
        seen.add(spine.ik_bone)
        chains.append(spine)

    _unique_chain_names(chains)

    pelvis = _pelvis_name(skeleton)

    if pelvis is None:
        legs = [chain for chain in chains if chain.kind == "leg" and chain.anchor]
        if legs:
            names = {bone.name: index for index, bone in enumerate(skeleton.bones)}

            def depth(name: str) -> int:
                steps = 0
                bone = skeleton.bones[names[name]]
                while not bone.is_root and bone.parent_id >= 0:
                    steps += 1
                    bone = skeleton.bones[bone.parent_id]
                return steps

            pelvis = min((chain.anchor for chain in legs), key=depth)

    return IkRig(
        source=source,
        armature=armature,
        pelvis=pelvis,
        bones=bones,
        chains=chains,
        helpers=_helpers(skeleton, points),
        jiggle=_jiggle_chains(skeleton, points, children),
    )


def _tail_offset(bone: bpy.types.Bone) -> Vector:
    """Return the bone tail as an offset from its head.

    scfile stores the real tail in the glTF node ``extras``. The glTF importer
    rotates the Y-up document into Blender's Z-up space, so the stored offset is
    converted the same way. Bones without the extra fall back to the tail the
    importer guessed.
    """

    raw = bone.get("tail")

    if raw is not None and len(raw) == 3:
        x, y, z = (float(value) for value in raw)
        return Vector((x, -z, y))

    return bone.tail_local - bone.head_local


def build_document(armature: bpy.types.Object, source: str = "") -> dict:
    """Build a rig document from the imported armature in the current scene."""

    bones = list(armature.data.bones)
    indexes = {bone.name: index for index, bone in enumerate(bones)}
    skeleton = ModelSkeleton(
        bones=[
            SkeletonBone(
                name=bone.name,
                parent_id=indexes[bone.parent.name] if bone.parent is not None else -1,
                position=bone.head_local.copy(),
                tail=_tail_offset(bone),
            )
            for bone in bones
        ]
    )

    return build_ik_rig(skeleton, source or armature.name, armature=armature.name).to_dict()
