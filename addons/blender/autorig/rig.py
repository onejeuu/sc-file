"""
Build animation rigs on armatures imported from ``scfile`` models.

The add-on inspects the imported skeleton directly: it classifies the bones,
detects the limb, torso and jiggle chains, and then builds the controls. The
model is exported to GLB/FBX; the real bone ``tail`` is stored in the glTF
``extras`` so the add-on can use accurate bone lengths.

Two workflows are available:

* **Generate Full Rig** builds a rigify-style control rig on the imported
  armature: real non-deforming control bones with custom shapes, root/pelvis and
  head controls, IK and pole targets for limbs and torso, foot/toe handles,
  per-chain IK influence and dedicated bone collections.
* **Quick IK (empties)** builds the lightweight empty-based IK constraint setup.
"""

from __future__ import annotations

import json
import math
import re
import time

import bpy
from mathutils import Matrix, Vector

from .detect import build_document


CONSTRAINT_PREFIX = "scfile_ik_"
OBJECT_PREFIX = "SCFILE_IK_"
CONTROL_COLLECTION = "SCFile IK Controls"

DRIVEN_COLLECTION = "SCFile IK Driven"
TARGET_COLLECTION = "SCFile IK Targets"
HELPER_COLLECTION = "SCFile Helpers"
BONE_COLLECTIONS = (DRIVEN_COLLECTION, TARGET_COLLECTION, HELPER_COLLECTION)

FIX_REST_PROPERTY = "scfile_ik_fix_rest"

FOOT_CONSTRAINT_PREFIX = f"{CONSTRAINT_PREFIX}foot_"
TOE_CONSTRAINT_PREFIX = f"{CONSTRAINT_PREFIX}toe_"
ATTACH_CONSTRAINT_PREFIX = f"{CONSTRAINT_PREFIX}attach_"
ATTACH_TARGET_PROPERTY = "scfile_ik_attach_target"
ATTACH_PARENT_PROPERTY = "scfile_ik_attach_parent"
ROOT_CONSTRAINT_NAME = f"{CONSTRAINT_PREFIX}root"
PELVIS_CONSTRAINT_NAME = f"{CONSTRAINT_PREFIX}pelvis"
PELVIS_CONTROL_NAME = f"{OBJECT_PREFIX}PELVIS"

# Full rig generation (rigify-style). Controls are real, non-deforming bones
# inside the imported armature, so they can carry custom shapes and be keyed in
# Pose mode while the mesh keeps its original skinning.
CONTROL_BONE_PREFIX = "CTRL-"
MECH_BONE_PREFIX = "MCH-"
WIDGET_OBJECT_PREFIX = "SCFILE_WGT_"
WIDGET_COLLECTION = "SCFile Widgets"
DEFORM_BONE_COLLECTION = "SCFile Deform"
CONTROL_BONE_COLLECTION = "SCFile Controls"
MECH_BONE_COLLECTION = "SCFile Mechanism"
RIG_MARKER = "scfile_ik_full_rig"
RIG_CHAINS_PROPERTY = "scfile_ik_rig_chains"
RIG_FK_PREFIX = "scfile_ik_fk_"

# Secondary motion. The skeleton stores the jiggle chains but no spring values,
# so the add-on simulates a damped spring per bone and exposes the tuning values
# in the SCFile panel.
JIGGLE_MARKER = "scfile_jiggle"
JIGGLE_CHAINS_PROPERTY = "scfile_jiggle_chains"
JIGGLE_COLLECTION = "SCFile Jiggle"
JIGGLE_COLOR = (1.0, 0.55, 0.12)
JIGGLE_STATE: dict[int, dict] = {}
JIGGLE_DEFAULT_STIFFNESS = 50.0
JIGGLE_DEFAULT_DAMPING = 20.0
JIGGLE_DEFAULT_GRAVITY = 0.15
JIGGLE_TIMER_INTERVAL = 1.0 / 60.0
_JIGGLE_TIMER_LAST: float | None = None


class SCFILE_PG_jiggle(bpy.types.PropertyGroup):
    """Per-armature settings for the secondary-motion simulation."""

    enabled: bpy.props.BoolProperty(
        name="Jiggle Physics",
        description="Simulate inertia on the detected *jiggle* bones",
        default=True,
    )
    live_update: bpy.props.BoolProperty(
        name="Live Update",
        description="Keep the springs running while the timeline is paused",
        default=True,
    )
    stiffness: bpy.props.FloatProperty(
        name="Stiffness",
        description="Spring strength that pulls jiggle bones back to rest",
        default=JIGGLE_DEFAULT_STIFFNESS,
        min=1.0,
        max=500.0,
        soft_max=250.0,
    )
    damping: bpy.props.FloatProperty(
        name="Damping",
        description="How quickly the oscillation settles (0 = never)",
        default=JIGGLE_DEFAULT_DAMPING,
        min=0.0,
        max=100.0,
        soft_max=40.0,
    )
    gravity: bpy.props.FloatProperty(
        name="Gravity",
        description="Downward pull applied to the simulated bone tips",
        default=JIGGLE_DEFAULT_GRAVITY,
        min=0.0,
        max=5.0,
        soft_max=1.0,
    )


COLOR_CONTROL = (0.22, 0.62, 1.0)
COLOR_MECH = (0.48, 0.48, 0.48)

# STALCRAFT rigs are authored looking down +Y (toes and knee helpers sit in
# front of the character), so the synthetic spine pole lives on that side.
SPINE_FORWARD = Vector((0.0, 1.0, 0.0))

COLOR_DRIVEN = (1.0, 0.22, 0.22)
COLOR_TARGET = (1.0, 0.75, 0.15)
COLOR_HELPER = (0.35, 0.35, 0.35)


def _detect(armature: bpy.types.Object) -> dict:
    return build_document(armature)


def _active_pose_bone(context: bpy.types.Context) -> bpy.types.PoseBone | None:
    pose_bone = context.active_pose_bone

    if pose_bone is not None:
        return pose_bone

    obj = context.object

    if obj is not None and obj.type == "ARMATURE" and obj.mode == "POSE":
        bone = obj.data.bones.active
        if bone is not None:
            return obj.pose.bones.get(bone.name)

    return None


def _find_armature(context: bpy.types.Context, name: str) -> bpy.types.Object:
    # The active/selected armature always wins so that the operator runs on the
    # rig the user picked, even when the document references a different (or
    # renamed) armature. The document name is only a fallback.
    active = context.object
    if active is not None and active.type == "ARMATURE":
        return active

    pose_bone = context.active_pose_bone
    if pose_bone is not None:
        armature = pose_bone.id_data
        if armature is not None and armature.type == "ARMATURE":
            return armature

    # A control empty is parented to the armature; use it as a hint.
    if active is not None and active.parent is not None and active.parent.type == "ARMATURE":
        return active.parent

    for selected in context.selected_objects:
        if selected.type == "ARMATURE":
            return selected

    obj = bpy.data.objects.get(name)
    if obj is not None and obj.type == "ARMATURE":
        return obj

    armatures = [item for item in context.scene.objects if item.type == "ARMATURE"]
    if len(armatures) == 1:
        return armatures[0]

    raise ValueError("Select an armature object first.")


def _document(armature: bpy.types.Object) -> dict:
    raw = armature.get("scfile_ik_document")

    if not raw:
        return {}

    try:
        return json.loads(raw)
    except (TypeError, ValueError):
        return {}


def _remember_bone(bone: bpy.types.Bone) -> None:
    if "scfile_ik_orig_palette" in bone:
        return

    bone["scfile_ik_orig_palette"] = bone.color.palette
    bone["scfile_ik_orig_normal"] = list(bone.color.custom.normal)
    bone["scfile_ik_orig_select"] = list(bone.color.custom.select)
    bone["scfile_ik_orig_active"] = list(bone.color.custom.active)
    bone["scfile_ik_orig_hide"] = bool(bone.hide)
    bone["scfile_ik_orig_hide_select"] = bool(bone.hide_select)


def _restore_bones(armature: bpy.types.Object) -> None:
    for bone in armature.data.bones:
        if "scfile_ik_orig_palette" not in bone:
            continue

        bone.color.palette = bone["scfile_ik_orig_palette"]
        bone.color.custom.normal = list(bone["scfile_ik_orig_normal"])
        select = bone.get("scfile_ik_orig_select")
        active = bone.get("scfile_ik_orig_active")
        if select is not None:
            bone.color.custom.select = list(select)
        if active is not None:
            bone.color.custom.active = list(active)
        bone.hide = bool(bone["scfile_ik_orig_hide"])
        bone.hide_select = bool(bone["scfile_ik_orig_hide_select"])

        for key in (
            "scfile_ik_orig_palette",
            "scfile_ik_orig_normal",
            "scfile_ik_orig_select",
            "scfile_ik_orig_active",
            "scfile_ik_orig_hide",
            "scfile_ik_orig_hide_select",
        ):
            if key in bone:
                del bone[key]


def _lock_pose_bone(pose_bone: bpy.types.PoseBone) -> None:
    """Lock a helper so it cannot be moved by hand while IK drives it."""

    if "scfile_ik_locked" in pose_bone:
        return

    pose_bone["scfile_ik_locked"] = True
    pose_bone["scfile_ik_lock_state"] = [
        *[bool(value) for value in pose_bone.lock_location],
        *[bool(value) for value in pose_bone.lock_rotation],
        *[bool(value) for value in pose_bone.lock_scale],
    ]
    pose_bone.lock_location = (True, True, True)
    pose_bone.lock_rotation = (True, True, True)
    pose_bone.lock_scale = (True, True, True)


def _unlock_pose_bone(pose_bone: bpy.types.PoseBone) -> None:
    state = pose_bone.get("scfile_ik_lock_state")

    if state is not None and len(state) == 9:
        pose_bone.lock_location = tuple(bool(value) for value in state[0:3])
        pose_bone.lock_rotation = tuple(bool(value) for value in state[3:6])
        pose_bone.lock_scale = tuple(bool(value) for value in state[6:9])

    for key in ("scfile_ik_locked", "scfile_ik_lock_state"):
        if key in pose_bone:
            del pose_bone[key]


def _unlock_pose_bones(armature: bpy.types.Object) -> None:
    for pose_bone in armature.pose.bones:
        if "scfile_ik_locked" in pose_bone:
            _unlock_pose_bone(pose_bone)


def _belongs_to(obj: bpy.types.Object, armature: bpy.types.Object) -> bool:
    """Return True when ``obj`` is parented to ``armature`` directly or through a control."""

    seen: set[str] = set()

    while obj is not None and obj.name not in seen:
        if obj == armature:
            return True
        seen.add(obj.name)
        obj = obj.parent

    return False


def _control_object(armature: bpy.types.Object, base_name: str) -> bpy.types.Object | None:
    """Find a control object that belongs to ``armature``.

    Object names are only unique per scene, so a second rig gets ``.001``
    suffixes. Looking the base name up globally would return the first rig's
    control, so always match the owner as well.
    """

    obj = bpy.data.objects.get(base_name)

    if obj is not None and _belongs_to(obj, armature):
        return obj

    prefix = f"{base_name}."

    for candidate in bpy.data.objects:
        if candidate.name.startswith(prefix) and _belongs_to(candidate, armature):
            return candidate

    return None


def _clear(armature: bpy.types.Object) -> None:
    if _is_mask(armature):
        _detach_mask(None, armature)

    for pose_bone in armature.pose.bones:
        for constraint in list(pose_bone.constraints):
            if constraint.name.startswith(CONSTRAINT_PREFIX):
                pose_bone.constraints.remove(constraint)

    doomed = [obj for obj in bpy.data.objects if obj.name.startswith(OBJECT_PREFIX) and _belongs_to(obj, armature)]

    for obj in doomed:
        bpy.data.objects.remove(obj, do_unlink=True)

    _unlock_pose_bones(armature)
    _restore_bones(armature)

    for name in BONE_COLLECTIONS:
        collection = armature.data.collections.get(name)
        if collection is not None:
            armature.data.collections.remove(collection)

    jiggle_collection = armature.data.collections.get(JIGGLE_COLLECTION)
    if jiggle_collection is not None:
        armature.data.collections.remove(jiggle_collection)

    _clear_jiggle(armature)

    collection = bpy.data.collections.get(CONTROL_COLLECTION)
    if collection is not None and not collection.objects:
        bpy.data.collections.remove(collection)

    _remove_full_rig(armature)


def _controls_collection(context: bpy.types.Context) -> bpy.types.Collection:
    """Return (creating if needed) the collection that holds the IK controls."""

    scene_collection = context.scene.collection
    collection = bpy.data.collections.get(CONTROL_COLLECTION)

    if collection is None:
        collection = bpy.data.collections.new(CONTROL_COLLECTION)

    if not any(child == collection for child in scene_collection.children):
        scene_collection.children.link(collection)

    return collection


def _empty(
    context: bpy.types.Context,
    armature: bpy.types.Object,
    collection: bpy.types.Collection,
    name: str,
    location: Vector,
    size: float,
    display: str = "SPHERE",
) -> bpy.types.Object:
    obj = bpy.data.objects.new(name, None)
    collection.objects.link(obj)

    obj.empty_display_type = display
    obj.empty_display_size = size
    obj.show_in_front = True
    obj.show_name = True
    obj.rotation_mode = "QUATERNION"
    obj.parent = armature
    obj.matrix_parent_inverse = Matrix.Identity(4)
    obj.location = location

    return obj


def _remember_rest(obj: bpy.types.Object) -> None:
    """Store the control's local transform so Reset can restore it."""

    obj["scfile_ik_rest_basis"] = [value for row in obj.matrix_basis for value in row]


def _restore_rest(obj: bpy.types.Object) -> None:
    data = obj.get("scfile_ik_rest_basis")

    if not data:
        return

    rows = [tuple(data[index : index + 4]) for index in range(0, 16, 4)]
    obj.matrix_basis = Matrix(rows)


def _bone_collection(armature: bpy.types.Object, name: str) -> bpy.types.BoneCollection:
    collection = armature.data.collections.get(name)

    if collection is None:
        collection = armature.data.collections.new(name)

    return collection


def _assign_bone(collection: bpy.types.BoneCollection, bone: bpy.types.Bone) -> None:
    if collection.bones.get(bone.name) is None:
        collection.assign(bone)


def _set_bone_color(bone: bpy.types.Bone, color: tuple[float, float, float]) -> None:
    _remember_bone(bone)

    bone.color.palette = "CUSTOM"
    bone.color.custom.normal = color
    bone.color.custom.select = tuple(min(1.0, value * 1.35) for value in color)
    bone.color.custom.active = tuple(min(1.0, value * 1.6) for value in color)


def _helper_names(armature: bpy.types.Object, document: dict) -> list[str]:
    chain_bones: set[str] = set()
    helpers: set[str] = set()

    for chain in document.get("chains", []):
        chain_bones.update(chain.get("bones", []))
        pole = (chain.get("pole") or {}).get("bone")
        if pole:
            helpers.add(pole)

    for bone in armature.data.bones:
        lowered = bone.name.lower()
        if "helper" in lowered or "scaler" in lowered:
            helpers.add(bone.name)

    helpers -= chain_bones
    return sorted(name for name in helpers if name in armature.data.bones)


def _decorate(
    context: bpy.types.Context,
    armature: bpy.types.Object,
    document: dict,
    *,
    color: bool,
    hide_helpers: bool,
) -> None:
    """Colour the bones by role and optionally hide the helper bones."""

    driven = _bone_collection(armature, DRIVEN_COLLECTION)
    targets = _bone_collection(armature, TARGET_COLLECTION)
    helpers = _bone_collection(armature, HELPER_COLLECTION)

    chain_bones: list[str] = []
    target_bones: list[str] = []

    for chain in document.get("chains", []):
        chain_bones.extend(chain.get("bones", []))
        target = (chain.get("target") or {}).get("bone")
        if target:
            target_bones.append(target)

    pelvis = document.get("pelvis")
    if pelvis:
        chain_bones.append(pelvis)

    helper_bones = set(_helper_names(armature, document))

    if hasattr(armature.data, "show_bone_colors"):
        armature.data.show_bone_colors = True

    for name in chain_bones:
        bone = armature.data.bones.get(name)
        if bone is None:
            continue
        _assign_bone(driven, bone)
        if color:
            _set_bone_color(bone, COLOR_DRIVEN)

    for name in target_bones:
        bone = armature.data.bones.get(name)
        if bone is None:
            continue
        _assign_bone(targets, bone)
        if color and name not in helper_bones:
            _set_bone_color(bone, COLOR_TARGET)

    for name in helper_bones:
        bone = armature.data.bones.get(name)
        if bone is None:
            continue
        _assign_bone(helpers, bone)
        if color:
            _set_bone_color(bone, COLOR_HELPER)
        if hide_helpers:
            _remember_bone(bone)
            bone.hide = True
            bone.hide_select = True
            pose_bone = armature.pose.bones.get(name)
            if pose_bone is not None:
                _lock_pose_bone(pose_bone)

    context.view_layer.update()


def _parent_keep_world(
    context: bpy.types.Context,
    parent: bpy.types.Object,
    child: bpy.types.Object,
) -> None:
    """Parent ``child`` to ``parent`` without moving it in world space."""

    context.view_layer.update()
    world = child.matrix_world.copy()

    child.parent = parent
    child.parent_type = "OBJECT"
    child.matrix_parent_inverse = Matrix.Identity(4)
    context.view_layer.update()

    child.matrix_world = world
    context.view_layer.update()


def _mask_bone_names(main: bpy.types.Object, mask: bpy.types.Object) -> list[str]:
    """Bones the mask shares with the rig, excluding generated controls."""

    main_names = main.data.bones.keys()

    return [
        bone.name
        for bone in mask.data.bones
        if bone.name in main_names and not bone.name.startswith((CONTROL_BONE_PREFIX, MECH_BONE_PREFIX))
    ]


def _is_mask(armature: bpy.types.Object) -> bool:
    return bool(armature.get(ATTACH_TARGET_PROPERTY))


def _attached_masks(main: bpy.types.Object) -> list[bpy.types.Object]:
    return [
        obj
        for obj in bpy.data.objects
        if obj.type == "ARMATURE" and obj is not main and obj.get(ATTACH_TARGET_PROPERTY) == main.name
    ]


def _detach_mask(context: bpy.types.Context | None, mask: bpy.types.Object) -> None:
    """Remove the follow constraints and restore the mask's previous parent."""

    context = context or bpy.context

    for pose_bone in mask.pose.bones:
        for constraint in list(pose_bone.constraints):
            if constraint.name.startswith(ATTACH_CONSTRAINT_PREFIX):
                pose_bone.constraints.remove(constraint)

    if ATTACH_TARGET_PROPERTY in mask:
        del mask[ATTACH_TARGET_PROPERTY]

    if ATTACH_PARENT_PROPERTY not in mask:
        return

    previous = mask.get(ATTACH_PARENT_PROPERTY)
    world = mask.matrix_world.copy()

    mask.parent = bpy.data.objects.get(previous) if previous else None
    mask.parent_type = "OBJECT"
    mask.matrix_parent_inverse = Matrix.Identity(4)
    context.view_layer.update()
    mask.matrix_world = world
    context.view_layer.update()

    del mask[ATTACH_PARENT_PROPERTY]


def _attach_mask(
    context: bpy.types.Context,
    main: bpy.types.Object,
    mask: bpy.types.Object,
) -> int:
    """Make ``mask`` follow ``main`` bone-for-bone by matching bone names.

    The mask keeps its own armature and skin, so its rest pose, mesh and vertex
    groups stay untouched. Every shared bone gets a pose-space ``Copy
    Transforms`` constraint that reads the matching bone on the main rig. Pose
    space is used because the two armature objects can sit at different world
    offsets; the mask then deforms exactly like the rig but stays where it is.
    The mask object is also parented to the main armature so moving the rig in
    Object mode carries the mask along.
    """

    names = _mask_bone_names(main, mask)

    if not names:
        return 0

    if ATTACH_PARENT_PROPERTY not in mask:
        mask[ATTACH_PARENT_PROPERTY] = mask.parent.name if mask.parent is not None else ""

    if mask.parent is not main:
        _parent_keep_world(context, main, mask)

    for name in names:
        pose_bone = mask.pose.bones.get(name)

        if pose_bone is None:
            continue

        for constraint in list(pose_bone.constraints):
            if constraint.name.startswith(ATTACH_CONSTRAINT_PREFIX):
                pose_bone.constraints.remove(constraint)

        constraint = pose_bone.constraints.new("COPY_TRANSFORMS")
        constraint.name = f"{ATTACH_CONSTRAINT_PREFIX}{name}"
        constraint.target = main
        constraint.subtarget = name
        constraint.target_space = "POSE"
        constraint.owner_space = "POSE"
        constraint.mix_mode = "REPLACE"

    mask[ATTACH_TARGET_PROPERTY] = main.name
    return len(names)


def _resolve_main(context: bpy.types.Context) -> bpy.types.Object:
    """Pick the rig the masks should follow.

    The active armature is not always the main rig: clicking the mask (or one of
    its meshes) and then Attach would otherwise try to drive the body from the
    mask. The armature with the most bones wins, and a mask that is already
    attached resolves to its target so re-attaching updates the same rig.
    """

    active = context.object

    if active is not None and active.type == "ARMATURE" and _is_mask(active):
        target = bpy.data.objects.get(active.get(ATTACH_TARGET_PROPERTY))

        if target is not None and target.type == "ARMATURE":
            return target

    pool: list[bpy.types.Object] = []

    for obj in context.selected_objects:
        if obj.type == "ARMATURE":
            pool.append(obj)
        elif obj.type == "MESH":
            for modifier in obj.modifiers:
                if modifier.type == "ARMATURE" and modifier.object is not None:
                    pool.append(modifier.object)

    if active is not None and active.type == "ARMATURE":
        pool.append(active)

    candidates = [obj for obj in dict.fromkeys(pool) if not _is_mask(obj)]

    def rank(obj: bpy.types.Object) -> tuple[int, bool]:
        return len(obj.data.bones), bool(obj.get(RIG_MARKER) or _document(obj))

    if candidates:
        chosen = max(candidates, key=rank)

        # Only the mask was selected/active: look for the larger rig it belongs
        # to in the scene instead of trying to drive the body from the mask.
        if len(candidates) == 1:
            smaller = chosen
            larger = [
                obj
                for obj in context.scene.objects
                if obj.type == "ARMATURE"
                and obj is not smaller
                and not _is_mask(obj)
                and len(obj.data.bones) > len(smaller.data.bones)
                and len(_mask_bone_names(obj, smaller)) / max(len(smaller.data.bones), 1) >= 0.5
            ]

            if larger:
                chosen = max(larger, key=rank)

        return chosen

    return _find_armature(context, "")


def _mask_candidates(context: bpy.types.Context, main: bpy.types.Object) -> list[bpy.types.Object]:
    """Armatures the user selected as masks, or plausible copies in the scene."""

    candidates: list[bpy.types.Object] = []

    for obj in context.selected_objects:
        if obj.type == "ARMATURE" and obj is not main:
            candidates.append(obj)
        elif obj.type == "MESH":
            for modifier in obj.modifiers:
                if modifier.type == "ARMATURE" and modifier.object not in (None, main):
                    candidates.append(modifier.object)

    if candidates:
        return list(dict.fromkeys(candidates))

    # Nothing selected: fall back to clearly matching skeletons, so a freshly
    # imported mask can be attached with the main rig active and nothing else.
    # Compare against the smaller skeleton and never treat a bigger rig as a
    # mask, otherwise selecting only the mask would attach the body the wrong
    # way around.
    main_bones = len(main.data.bones)

    for obj in context.scene.objects:
        if obj.type != "ARMATURE" or obj is main or _is_mask(obj):
            continue

        bones = len(obj.data.bones)

        if not bones or bones > main_bones:
            continue

        shared = len(_mask_bone_names(main, obj))

        if shared / min(bones, main_bones) >= 0.5:
            candidates.append(obj)

    return candidates


def _pose_head(
    context: bpy.types.Context,
    armature: bpy.types.Object,
    name: str,
) -> Vector:
    """Return an evaluated pose bone head in armature space.

    Constraint results live on the evaluated copy of the object. Reading the
    original pose data after changing an IK property returns stale values, so
    the pole solve must always go through the dependency graph.
    """

    evaluated = armature.evaluated_get(context.evaluated_depsgraph_get())
    return evaluated.pose.bones[name].head.copy()


def _target_world(armature: bpy.types.Object, constraint: bpy.types.Constraint) -> Matrix | None:
    """Return the constraint target transform in world space.

    A target is either an empty/object (the quick IK setup) or a control bone
    inside the same armature (the full rig). Both are read the same way.
    """

    subtarget = getattr(constraint, "subtarget", "")

    if subtarget:
        pose_bone = armature.pose.bones.get(subtarget)
        if pose_bone is not None:
            return armature.matrix_world @ pose_bone.matrix

    target = getattr(constraint, "target", None)

    if target is not None:
        return target.matrix_world.copy()

    return None


def _set_target_world(
    armature: bpy.types.Object,
    constraint: bpy.types.Constraint,
    world: Matrix,
) -> None:
    """Write a world-space transform into an object or a control-bone target."""

    subtarget = getattr(constraint, "subtarget", "")

    if subtarget:
        pose_bone = armature.pose.bones.get(subtarget)
        if pose_bone is not None:
            pose_bone.matrix = armature.matrix_world.inverted() @ world
            return

    target = getattr(constraint, "target", None)

    if target is not None:
        target.matrix_world = world


def _reset_control(armature: bpy.types.Object, control_name: str) -> None:
    pose_bone = armature.pose.bones.get(control_name)

    if pose_bone is not None:
        pose_bone.matrix_basis = Matrix.Identity(4)


POLE_ANGLE_PROPERTY = "scfile_ik_pole_angles"


def _store_pole_angle(armature: bpy.types.Object, constraint, angle: float) -> None:
    store = dict(armature.get(POLE_ANGLE_PROPERTY) or {})
    store[constraint.name] = float(angle)
    armature[POLE_ANGLE_PROPERTY] = store


def _stored_pole_angle(armature: bpy.types.Object, constraint) -> float | None:
    store = armature.get(POLE_ANGLE_PROPERTY) or {}

    if constraint.name in store:
        return float(store[constraint.name])

    target = getattr(constraint, "target", None)

    if target is not None and not getattr(constraint, "subtarget", ""):
        value = target.get("scfile_ik_pole_angle")
        if value is not None:
            return float(value)

    return None


def _pole_world(armature: bpy.types.Object, constraint: bpy.types.Constraint) -> Vector | None:
    """Return the pole target position in world space, if there is one."""

    subtarget = getattr(constraint, "pole_subtarget", "")

    if subtarget:
        pose_bone = armature.pose.bones.get(subtarget)
        if pose_bone is not None:
            return armature.matrix_world @ pose_bone.matrix.translation

    target = getattr(constraint, "pole_target", None)

    if target is not None:
        return target.matrix_world.translation.copy()

    return None


def _solve_pole_angle(
    context: bpy.types.Context,
    armature: bpy.types.Object,
    constraint: bpy.types.IKConstraint,
    upper_name: str,
    lower_name: str,
    pole_position: Vector,
) -> float:
    """Find the pole angle that bends the chain towards the pole helper.

    ``_fix_lengths`` gives the chain a small rest bend, which is what makes
    ``pole_angle`` matter at all. At the rest pose the target sits at full
    reach, so the chain is fully extended and singular again. To pick the
    angle we temporarily pull the target inwards, sweep the angle and keep the
    one whose elbow/knee lies on the pole-helper side.

    The target is parented to a bone, so its ``location`` is local. All math
    below works in world space to stay independent of that parenting.
    """

    context.view_layer.update()
    original_world = _target_world(armature, constraint)

    if original_world is None:
        return 0.0

    pole_world = armature.matrix_world @ pole_position
    root = armature.matrix_world @ _pose_head(context, armature, upper_name)
    offset = original_world.translation - root
    reach = offset.length

    if reach < 1e-6:
        return 0.0

    direction = offset / reach
    pole_offset = pole_world - root
    perp = pole_offset - direction * pole_offset.dot(direction)

    if perp.length < 1e-6:
        return 0.0

    perp.normalize()

    # Pull the target inwards so the solver has to bend the chain.
    pulled = original_world.copy()
    pulled.translation = root + direction * (reach * 0.7)
    _set_target_world(armature, constraint, pulled)
    context.view_layer.update()

    def evaluate(angle: float) -> float:
        constraint.pole_angle = math.radians(angle)
        context.view_layer.update()

        joint = armature.matrix_world @ _pose_head(context, armature, lower_name)
        # We want the elbow/knee on the pole-helper side of the chain.
        return -(joint - root).dot(perp)

    best_angle = 0.0
    best_error = evaluate(best_angle)

    for angle in range(-180, 181, 10):
        error = evaluate(float(angle))
        if error < best_error:
            best_angle, best_error = float(angle), error

    for step, radius in ((1.0, 10.0), (0.1, 1.0)):
        start = best_angle - radius
        count = int(radius * 2 / step)
        for index in range(count + 1):
            angle = start + index * step
            error = evaluate(angle)
            if error < best_error:
                best_angle, best_error = angle, error

    _set_target_world(armature, constraint, original_world)
    constraint.pole_angle = math.radians(best_angle)
    context.view_layer.update()

    return best_angle


def _chain_rest_names(chains: list[dict], edit_bones) -> list[str]:
    names: list[str] = []

    for chain in chains:
        for name in chain.get("bones", []):
            if name in edit_bones and name not in names:
                names.append(name)

        target = (chain.get("target") or {}).get("bone")
        if target and target in edit_bones and target not in names:
            names.append(target)

    return names


def _remember_chain_rest(armature: bpy.types.Object, edit_bones, chains: list[dict]) -> None:
    """Store the chain bones' original rest matrices on the first import."""

    stored = dict(armature.get(FIX_REST_PROPERTY) or {})
    changed = False

    for name in _chain_rest_names(chains, edit_bones):
        if name in stored:
            continue

        stored[name] = [value for row in edit_bones[name].matrix for value in row]
        changed = True

    if changed:
        armature[FIX_REST_PROPERTY] = stored


def _restore_chain_rest(armature: bpy.types.Object, edit_bones, chains: list[dict]) -> None:
    """Put the chain bones back before re-applying the length fix.

    Without this, every re-import shortens and bends the chain a little more,
    because the fix is applied to the already-fixed rest pose.
    """

    stored = armature.get(FIX_REST_PROPERTY)

    if not stored:
        return

    for name in _chain_rest_names(chains, edit_bones):
        values = stored.get(name)

        if not values:
            continue

        rows = [tuple(values[index : index + 4]) for index in range(0, 16, 4)]
        edit_bones[name].matrix = Matrix(rows)


def _fix_lengths(
    context: bpy.types.Context,
    armature: bpy.types.Object,
    chains: list[dict],
    document: dict | None = None,
) -> None:
    """Align chain bones with the real joints and add a tiny rest bend.

    Two separate problems are solved here:

    1. The glTF importer guesses bone tails, so bone lengths may not match the
       actual elbows and knees. IK bends the chain at those guessed lengths,
       which folds the mesh into itself. Pointing each bone at the next joint
       fixes that.
    2. The source rest pose has perfectly straight limbs. For a straight chain
       Blender's IK solver has no preferred bending plane and ignores
       ``pole_angle`` entirely, so the limb flips unpredictably. A small bend
       away from the helper gives the solver a stable plane.
    """

    active = context.view_layer.objects.active
    was_edit = armature.mode == "EDIT"

    if not was_edit:
        for obj in context.selected_objects:
            obj.select_set(False)
        armature.select_set(True)
        context.view_layer.objects.active = armature
        bpy.ops.object.mode_set(mode="EDIT")

    edit_bones = armature.data.edit_bones

    try:
        _remember_chain_rest(armature, edit_bones, chains)
        _restore_chain_rest(armature, edit_bones, chains)

        for chain in chains:
            names = [name for name in chain.get("bones", []) if name in edit_bones]
            if len(names) < 2:
                continue

            target_data = chain.get("target") or {}
            target_name = target_data.get("bone")
            segments = list(zip(names, names[1:]))
            target_position = None

            if target_name and target_name in edit_bones:
                segments.append((names[-1], target_name))
            elif document is not None:
                target_position = _document_position(armature, document, target_data.get("position"))

            # Disconnect first so changing a tail cannot move a child head.
            for name, _ in segments:
                edit_bones[name].use_connect = False

            for name, next_name in segments:
                bone = edit_bones[name]
                joint = edit_bones[next_name].head
                if (joint - bone.head).length > 1e-5:
                    bone.tail = joint.copy()

            if target_position is not None:
                # The chain has no hand/foot bone (for example ``arm.left`` on
                # some outfits). Extend the last bone to the wrist/ankle found
                # in the detected skeleton, otherwise the IK chain is too short
                # and folds into the body.
                bone = edit_bones[names[-1]]
                if (target_position - bone.head).length > 1e-5:
                    bone.tail = target_position.copy()

            _bend_rest_pose(
                edit_bones,
                names,
                target_name,
                chain.get("pole") or {},
                chain.get("kind"),
            )

    finally:
        if not was_edit:
            bpy.ops.object.mode_set(mode="OBJECT")
            context.view_layer.objects.active = active

    context.view_layer.update()


BEND_RATIO = 0.02
"""Rest bend as a fraction of the chain length.

A perfectly straight chain is a singular configuration: Blender's IK solver has
no preferred bending plane and simply refuses to bend, so the limb never follows
the target. A tiny bend breaks that symmetry. It is kept small so the bind pose
(and therefore the skinned mesh) stays almost unchanged.
"""

REST_SHORTEN = 0.008
"""How much shorter the rest chain is than its full length.

A limb whose rest pose is at full extension is singular: the slightest target
movement snaps the joint across the chain axis. Pulling the middle joint in by a
few percent keeps the joint clearly bent at all times, which is what makes
posing predictable.
"""

POLE_OFFSET = 0.6
"""How far the pole control is pushed sideways, as a fraction of chain length.

Blender flips the limb when the line root->target becomes parallel to
root->pole. In these game rigs the pole helper often sits almost on the chain
axis, so that happens after only a small movement. Pushing the pole control out
along the same perpendicular direction keeps the plane well defined over the
whole usable range.
"""


def _bend_rest_pose(
    edit_bones,
    names: list[str],
    target_name: str | None,
    pole_data: dict,
    kind: str | None = None,
) -> None:
    """Pull the middle joint in and sideways so the chain is never singular.

    Three things happen here:

    * the joint moves towards the pole helper, which gives the solver a
      bending plane and makes ``pole_angle`` meaningful;
    * the lower bone is slightly shortened, so the chain is no longer at full
      extension. At full extension a tiny target move snaps the joint across
      the chain axis, which is what looks like the limb turning inside out;
    * the upper bone tail follows the joint, keeping the limb continuous.

    The offsets are a few percent of the chain length. They are applied in
    ``edit_bones`` before IK exists, so the skinned mesh is only affected by
    the (sub-millimetre) change of the bones themselves.
    """

    if len(names) < 2:
        return

    upper = edit_bones[names[0]]
    lower = edit_bones[names[-1]]

    tip = edit_bones[target_name].head if target_name and target_name in edit_bones else lower.tail

    chain = tip - upper.head
    length = chain.length

    if length < 1e-6:
        return

    direction = chain / length
    pole_name = pole_data.get("bone")
    bend = None

    if pole_name and pole_name in edit_bones:
        to_pole = edit_bones[pole_name].head - upper.head
        sideways = to_pole - direction * to_pole.dot(direction)
        if sideways.length > 1e-6:
            bend = sideways

    if bend is None and kind == "spine":
        forward = SPINE_FORWARD - direction * direction.dot(SPINE_FORWARD)
        if forward.length > 1e-6:
            bend = forward

    if bend is None:
        bend = direction.cross(upper.z_axis.normalized())

    if bend.length < 1e-6:
        bend = direction.cross(upper.x_axis)

    if bend.length < 1e-6:
        return

    bend.normalize()

    # Pull the joint along the chain (shortens it) and sideways towards pole.
    upper_length = upper.length
    joint = upper.head + direction * (upper_length * (1.0 - REST_SHORTEN * 2.0))
    joint = joint + bend * (length * BEND_RATIO)

    lower.head = joint
    upper.tail = joint.copy()


def _bone_parent(
    context: bpy.types.Context,
    armature: bpy.types.Object,
    obj: bpy.types.Object,
    bone_name: str,
) -> None:
    """Parent an object to a bone while keeping its current placement."""

    # The object was just created and positioned, so the dependency graph must
    # be refreshed before its world matrix can be trusted.
    context.view_layer.update()
    world = obj.matrix_world.copy()

    obj.parent = armature
    obj.parent_type = "BONE"
    obj.parent_bone = bone_name
    context.view_layer.update()

    obj.matrix_world = world
    context.view_layer.update()


def _pole_position(
    armature: bpy.types.Object,
    bones: list[str],
    pole_bone: bpy.types.Bone,
) -> Vector:
    """Return an armature-space pole position pushed off the chain axis.

    The game rigs place the pole helper almost on the limb axis, so the IK bend
    plane collapses after only a small movement and the limb flips. Keep the
    helper's side, but move the control out along the perpendicular so the plane
    stays well defined.
    """

    if len(bones) < 2:
        return pole_bone.head_local.copy()

    upper = armature.data.bones[bones[0]]
    lower = armature.data.bones[bones[-1]]
    chain_length = sum(armature.data.bones[name].length for name in bones)

    root = upper.head_local
    axis = lower.tail_local - root
    fallback = pole_bone.head_local.copy()

    if axis.length < 1e-6:
        return fallback

    axis.normalize()
    to_pole = pole_bone.head_local - root
    sideways = to_pole - axis * to_pole.dot(axis)

    if sideways.length < 1e-6:
        return fallback

    sideways.normalize()
    return lower.head_local + sideways * (chain_length * POLE_OFFSET)


def _spine_pole_position(armature: bpy.types.Object, bones: list[str]) -> Vector:
    """Return a stable pole position in front of the chest.

    The spine chain has no helper bone, and the source coordinates are stored
    Y-up while Blender works Z-up, so the position is rebuilt from the actual
    bone rather than taken from the detected document.
    """

    lower = armature.data.bones[bones[-1]]
    chain_length = sum(armature.data.bones[name].length for name in bones)
    offset = max(chain_length * 0.5, lower.length * 0.5, 0.05)

    return lower.head_local + SPINE_FORWARD * offset


def _toe_bone(armature: bpy.types.Object, foot_name: str) -> bpy.types.Bone | None:
    candidates = [
        foot_name.replace("foot", "toe"),
        foot_name.replace("Foot", "Toe"),
    ]

    foot = armature.data.bones.get(foot_name)
    if foot is not None:
        for child in foot.children:
            if "toe" in child.name.lower():
                candidates.append(child.name)

    for name in candidates:
        bone = armature.data.bones.get(name)
        if bone is not None:
            return bone

    return None


def _apply_foot(
    context: bpy.types.Context,
    armature: bpy.types.Object,
    chain: dict,
    collection: bpy.types.Collection,
    label: str,
) -> None:
    """Add a rotation handle for the foot and, when present, the toe.

    The foot stays outside the IK chain, so it can be rotated freely. A Copy
    Rotation constraint with world space keeps the handle aligned with the
    bone at rest and lets the user pitch/roll the foot without touching bones.
    """

    target_name = (chain.get("target") or {}).get("bone")

    if not target_name or "foot" not in target_name.lower():
        return

    foot = armature.data.bones.get(target_name)
    bones = [name for name in chain.get("bones", []) if name in armature.data.bones]

    if foot is None or not bones:
        return

    lower_name = bones[-1]
    direction = foot.tail_local - foot.head_local

    if direction.length < 1e-6:
        return

    direction.normalize()
    foot_local = foot.head_local + direction * (foot.length * 0.35)
    foot_world = armature.matrix_world @ foot.matrix_local
    foot_world.translation = armature.matrix_world @ foot_local

    foot_control = _empty(
        context,
        armature,
        collection,
        f"{OBJECT_PREFIX}{label}_FOOT",
        foot_local,
        max(foot.length * 0.5, 0.02),
        display="CIRCLE",
    )
    foot_control.matrix_world = foot_world
    _bone_parent(context, armature, foot_control, lower_name)
    _remember_rest(foot_control)

    constraint = armature.pose.bones[foot.name].constraints.new("COPY_ROTATION")
    constraint.name = f"{FOOT_CONSTRAINT_PREFIX}{label}"
    constraint.target = foot_control
    constraint.target_space = "WORLD"
    constraint.owner_space = "WORLD"
    constraint.mix_mode = "REPLACE"

    toe = _toe_bone(armature, foot.name)

    if toe is None:
        return

    toe_direction = toe.tail_local - toe.head_local

    if toe_direction.length < 1e-6:
        return

    toe_direction.normalize()
    toe_local = toe.head_local + toe_direction * (toe.length * 0.35)
    toe_world = armature.matrix_world @ toe.matrix_local
    toe_world.translation = armature.matrix_world @ toe_local

    toe_control = _empty(
        context,
        armature,
        collection,
        f"{OBJECT_PREFIX}{label}_TOE",
        toe_local,
        max(toe.length * 0.5, 0.015),
        display="CIRCLE",
    )
    toe_control.matrix_world = toe_world
    _bone_parent(context, armature, toe_control, foot.name)
    _remember_rest(toe_control)

    constraint = armature.pose.bones[toe.name].constraints.new("COPY_ROTATION")
    constraint.name = f"{TOE_CONSTRAINT_PREFIX}{label}"
    constraint.target = toe_control
    constraint.target_space = "WORLD"
    constraint.owner_space = "WORLD"
    constraint.mix_mode = "REPLACE"


def _constraint_for(armature: bpy.types.Object, name: str):
    wanted = f"{CONSTRAINT_PREFIX}{name}"

    for pose_bone in armature.pose.bones:
        for constraint in pose_bone.constraints:
            if constraint.name == wanted:
                return constraint

    return None


def _constraint_pairs(armature: bpy.types.Object) -> list[tuple[bpy.types.PoseBone, bpy.types.Constraint]]:
    return [
        (pose_bone, constraint)
        for pose_bone in armature.pose.bones
        for constraint in pose_bone.constraints
        if constraint.type == "IK" and constraint.name.startswith(CONSTRAINT_PREFIX)
    ]


def _pairs_for_chain(armature: bpy.types.Object, name: str):
    wanted = f"{CONSTRAINT_PREFIX}{name}"
    return [
        (pose_bone, constraint) for pose_bone, constraint in _constraint_pairs(armature) if constraint.name == wanted
    ]


def _pairs_for_bone(armature: bpy.types.Object, bone_name: str):
    return [
        (pose_bone, constraint)
        for pose_bone, constraint in _constraint_pairs(armature)
        if _chain_has(armature, pose_bone.name, constraint.chain_count, bone_name)
    ]


def _resolve_pairs(
    context: bpy.types.Context,
    armature: bpy.types.Object,
    chain_name: str,
    all_chains: bool,
    *,
    fallback_all: bool = True,
):
    if chain_name:
        return _pairs_for_chain(armature, chain_name)

    if all_chains:
        return _constraint_pairs(armature)

    pose_bone = _active_pose_bone(context)

    if pose_bone is None:
        return _constraint_pairs(armature)

    pairs = _pairs_for_bone(armature, pose_bone.name)

    if pairs:
        return pairs

    return _constraint_pairs(armature) if fallback_all else []


def _chains(armature: bpy.types.Object) -> list[dict]:
    document = _document(armature)
    chains = document.get("chains")

    if chains is not None:
        return chains

    return [
        {
            "name": constraint.name[len(CONSTRAINT_PREFIX) :],
            "ik_bone": pose_bone.name,
            "bones": [],
            "target": {},
            "pole": {},
        }
        for pose_bone, constraint in _constraint_pairs(armature)
    ]


def _chain_bones_from_constraint(armature: bpy.types.Object, constraint) -> list[bpy.types.Bone]:
    for pose_bone in armature.pose.bones:
        if not any(item == constraint for item in pose_bone.constraints):
            continue

        bones: list[bpy.types.Bone] = []
        bone = armature.data.bones.get(pose_bone.name)

        for _ in range(max(int(constraint.chain_count), 1)):
            if bone is None:
                break
            bones.append(bone)
            bone = bone.parent

        return list(reversed(bones))

    return []


def _snap_pairs(
    context: bpy.types.Context,
    armature: bpy.types.Object,
    pairs,
) -> int:
    """Move each target onto the current limb tip, preserving the FK pose."""

    context.view_layer.update()
    evaluated = armature.evaluated_get(context.evaluated_depsgraph_get())
    moves: list[tuple[bpy.types.Constraint, Matrix]] = []

    for pose_bone, constraint in pairs:
        matrix = _target_world(armature, constraint)
        if matrix is None:
            continue
        tip = evaluated.pose.bones[pose_bone.name].tail.copy()
        matrix.translation = armature.matrix_world @ tip
        moves.append((constraint, matrix))

    for constraint, matrix in moves:
        _set_target_world(armature, constraint, matrix)

    context.view_layer.update()
    return len(moves)


def _snap_fk_to_pose(
    context: bpy.types.Context,
    armature: bpy.types.Object,
    pairs,
) -> int:
    """Copy the current (IK) pose onto the FK controls before switching to FK."""

    context.view_layer.update()
    evaluated = armature.evaluated_get(context.evaluated_depsgraph_get())
    moves: list[tuple[str, Matrix]] = []

    for _pose_bone, constraint in pairs:
        label = constraint.name[len(CONSTRAINT_PREFIX) :]
        prefix = f"{CONTROL_BONE_PREFIX}{label}-FK-"

        for pose_bone in armature.pose.bones:
            if not pose_bone.name.startswith(prefix):
                continue

            deform_name = pose_bone.name[len(prefix) :]
            deform = evaluated.pose.bones.get(deform_name)

            if deform is not None:
                moves.append((pose_bone.name, deform.matrix.copy()))

    for control_name, matrix in moves:
        pose_bone = armature.pose.bones.get(control_name)

        if pose_bone is not None:
            pose_bone.matrix = matrix
        # Update after every write: child FK controls need the new parent
        # matrix to compute their basis correctly.
        context.view_layer.update()

    return len(moves)


def _reset_pairs(
    context: bpy.types.Context,
    armature: bpy.types.Object,
    pairs,
) -> int:
    for pose_bone, constraint in pairs:
        label = constraint.name[len(CONSTRAINT_PREFIX) :]

        for suffix in ("TARGET", "POLE", "FOOT", "TOE"):
            obj = _control_object(armature, f"{OBJECT_PREFIX}{label}_{suffix}")
            if obj is not None:
                _restore_rest(obj)

        # Full-rig controls are bones inside the armature; reset them (and
        # their object handles when those are active) too.
        for subtarget in (constraint.subtarget, constraint.pole_subtarget):
            if subtarget:
                _reset_control(armature, subtarget)

        for suffix in ("FOOT", "TOE"):
            _reset_control(armature, f"{CONTROL_BONE_PREFIX}{label}-{suffix}")

        fk_prefix = f"{CONTROL_BONE_PREFIX}{label}-FK-"

        for control in armature.pose.bones:
            if control.name.startswith(fk_prefix):
                _reset_control(armature, control.name)

        bone = armature.data.bones.get(pose_bone.name)

        for _ in range(max(int(constraint.chain_count), 1)):
            if bone is None:
                break
            armature.pose.bones[bone.name].matrix_basis = Matrix.Identity(4)
            bone = bone.parent

        # The foot and toe sit outside the IK chain, so reset them through
        # their own Copy Rotation constraints.
        for prefix in (FOOT_CONSTRAINT_PREFIX, TOE_CONSTRAINT_PREFIX):
            wanted = f"{prefix}{label}"
            for pose in armature.pose.bones:
                if any(item.name == wanted for item in pose.constraints):
                    pose.matrix_basis = Matrix.Identity(4)

        angle = _stored_pole_angle(armature, constraint)

        if angle is not None:
            constraint.pole_angle = math.radians(float(angle))

    context.view_layer.update()
    return len(pairs)


def _sweep_flips(
    context: bpy.types.Context,
    armature: bpy.types.Object,
    constraint,
    upper: str,
    lower: str,
    length: float,
) -> tuple[int, float]:
    saved = _target_world(armature, constraint)
    pole_world = _pole_world(armature, constraint)

    if saved is None or pole_world is None:
        return 0, 0.0

    enabled = constraint.enabled

    root = armature.matrix_world @ armature.data.bones[upper].head_local
    tip = armature.matrix_world @ armature.data.bones[lower].tail_local
    axis = (tip - root).normalized()
    perp = pole_world - root
    perp = perp - axis * perp.dot(axis)

    if perp.length < 1e-6:
        return 0, 0.0

    perp.normalize()
    constraint.enabled = True
    context.view_layer.update()

    previous = None
    flips = 0
    worst = 0.0

    for step in range(-8, 17):
        t = step / 12.0
        world = tip + perp * (0.3 * t)
        vector = world - root

        if vector.length > length * 0.9:
            world = root + vector.normalized() * (length * 0.9)

        matrix = saved.copy()
        matrix.translation = world
        _set_target_world(armature, constraint, matrix)
        context.view_layer.update()

        evaluated = armature.evaluated_get(context.evaluated_depsgraph_get())
        joint = armature.matrix_world @ evaluated.pose.bones[lower].head
        foot = armature.matrix_world @ evaluated.pose.bones[lower].tail
        worst = max(worst, (foot - world).length)

        direction = (world - root).normalized()
        offset = joint - root
        offset = offset - direction * offset.dot(direction)
        side = offset.normalized().dot(perp) if offset.length > 1e-5 else 0.0

        if previous is not None and side * previous < -0.01:
            flips += 1

        previous = side

    _set_target_world(armature, constraint, saved)
    constraint.enabled = enabled
    context.view_layer.update()
    return flips, worst


def _check_chain(context: bpy.types.Context, armature: bpy.types.Object, chain: dict) -> str:
    name = chain.get("name") or "?"
    bones = [bone for bone in chain.get("bones", []) if bone in armature.data.bones]

    if len(bones) < 2:
        return f"{name}: missing chain bones"

    constraint = _constraint_for(armature, name)

    if constraint is None:
        if chain.get("kind") == "spine":
            return f"{name}: FK chain (OK)"
        return f"{name}: no IK constraint"

    upper, lower = bones[0], bones[-1]
    length = sum(armature.data.bones[bone].length for bone in bones)
    root = armature.matrix_world @ armature.data.bones[upper].head_local
    target = _target_world(armature, constraint)

    if target is None:
        return f"{name}: no target"

    problems: list[str] = []
    reach = (target.translation - root).length

    if reach > length * 1.001:
        problems.append(f"out of reach {reach:.2f}/{length:.2f}")

    upper_bone = armature.data.bones[upper]
    lower_bone = armature.data.bones[lower]
    first = upper_bone.tail_local - upper_bone.head_local
    second = lower_bone.tail_local - lower_bone.head_local

    if first.length > 1e-6 and second.length > 1e-6:
        angle = math.degrees(first.normalized().angle(second.normalized()))
        if angle < 0.5:
            problems.append("straight rest chain")

    flips, worst = _sweep_flips(context, armature, constraint, upper, lower, length)

    if flips:
        problems.append(f"{flips} flip(s)")

    if worst > 0.01:
        problems.append(f"reach error {worst:.3f}")

    if problems:
        return f"{name}: WARN - " + ", ".join(problems)

    return f"{name}: OK"


def _apply_pelvis(
    context: bpy.types.Context,
    armature: bpy.types.Object,
    pelvis_name: str,
    collection: bpy.types.Collection,
) -> bool:
    """Create a movable hip control and make the hip bone follow it."""

    bone = armature.data.bones.get(pelvis_name)

    if bone is None:
        return False

    world = armature.matrix_world @ bone.matrix_local

    control = _empty(
        context,
        armature,
        collection,
        PELVIS_CONTROL_NAME,
        world.translation.copy(),
        max(bone.length * 0.35, 0.04),
        display="CUBE",
    )
    control.matrix_world = world

    if bone.parent is not None:
        _bone_parent(context, armature, control, bone.parent.name)

    _remember_rest(control)

    pose_bone = armature.pose.bones[pelvis_name]
    constraint = pose_bone.constraints.new("COPY_TRANSFORMS")
    constraint.name = PELVIS_CONSTRAINT_NAME
    constraint.target = control
    constraint.target_space = "WORLD"
    constraint.owner_space = "WORLD"
    constraint.mix_mode = "REPLACE"

    _lock_pose_bone(pose_bone)

    return True


def _reset_pelvis(context: bpy.types.Context, armature: bpy.types.Object) -> bool:
    control = _control_object(armature, PELVIS_CONTROL_NAME)

    if control is None:
        return False

    _restore_rest(control)

    for pose_bone in armature.pose.bones:
        if any(constraint.name.startswith(PELVIS_CONSTRAINT_NAME) for constraint in pose_bone.constraints):
            pose_bone.matrix_basis = Matrix.Identity(4)

    context.view_layer.update()
    return True


def _reset_fk_chain(armature: bpy.types.Object, label: str) -> int:
    prefix = f"{CONTROL_BONE_PREFIX}{label}-FK-"
    count = 0

    for pose_bone in armature.pose.bones:
        if pose_bone.name.startswith(prefix):
            _reset_control(armature, pose_bone.name)
            count += 1

    return count


def _reset_rig_controls(armature: bpy.types.Object) -> None:
    names = {
        f"{CONTROL_BONE_PREFIX}root",
        f"{CONTROL_BONE_PREFIX}pelvis",
        f"{CONTROL_BONE_PREFIX}head",
    }

    for pose_bone in armature.pose.bones:
        if pose_bone.name.startswith(CONTROL_BONE_PREFIX) and "-FK-" in pose_bone.name:
            names.add(pose_bone.name)

        if pose_bone.name.startswith(f"{CONTROL_BONE_PREFIX}shoulder-"):
            names.add(pose_bone.name)

    for name in names:
        _reset_control(armature, name)


def _document_mapping(
    armature: bpy.types.Object,
    document: dict,
) -> tuple[Vector, Vector, Matrix, float] | None:
    """Build a transform from skeleton coordinates to armature-local space."""

    pairs: list[tuple[str, Vector, Vector]] = []

    for entry in document.get("bones") or []:
        if not isinstance(entry, dict):
            continue

        name = entry.get("name")
        head = entry.get("head")

        if not name or not isinstance(head, (list, tuple)) or len(head) < 3:
            continue

        data = armature.data.bones.get(name)

        if data is not None:
            pairs.append((name, Vector(head), data.head_local.copy()))

    if len(pairs) < 3:
        return None

    origin = None

    for preferred in ("root", "pelvic", "pelvic_0"):
        for pair in pairs:
            if pair[0] == preferred:
                origin = pair
                break

        if origin is not None:
            break

    if origin is None:
        origin = pairs[0]

    far = max(pairs, key=lambda pair: (pair[1] - origin[1]).length)

    if (far[1] - origin[1]).length < 1e-6:
        return None

    third = None
    area = 0.0

    for pair in pairs:
        span = (far[1] - origin[1]).cross(pair[1] - origin[1]).length

        if span > area:
            area = span
            third = pair

    if third is None or area < 1e-9:
        return None

    def frame(a: Vector, b: Vector, c: Vector) -> Matrix | None:
        first = b - a

        if first.length < 1e-9:
            return None

        first.normalize()

        second = c - a
        second -= first * second.dot(first)

        if second.length < 1e-9:
            return None

        second.normalize()
        third_axis = first.cross(second)

        return Matrix((first, second, third_axis)).transposed()

    source = frame(origin[1], far[1], third[1])
    target = frame(origin[2], far[2], third[2])

    if source is None or target is None:
        return None

    rotation = target @ source.transposed()
    scale = (far[2] - origin[2]).length / max((far[1] - origin[1]).length, 1e-9)

    return origin[1].copy(), origin[2].copy(), rotation, scale


def _document_position(
    armature: bpy.types.Object,
    document: dict,
    position,
) -> Vector | None:
    """Map a skeleton-space point into the armature's local space."""

    if not isinstance(position, (list, tuple)) or len(position) < 3:
        return None

    mapping = _document_mapping(armature, document)

    if mapping is None:
        return None

    source_origin, target_origin, rotation, scale = mapping
    return target_origin + rotation @ ((Vector(position) - source_origin) * scale)


def _apply_chain(
    context: bpy.types.Context,
    armature: bpy.types.Object,
    chain: dict,
    document: dict,
    *,
    auto_pole_angle: bool,
) -> None:
    bones = [name for name in chain.get("bones", []) if name in armature.data.bones]
    ik_name = chain.get("ik_bone")

    if not bones or ik_name not in bones:
        raise ValueError(f"Chain {chain.get('name')!r} references missing bones.")

    upper_bone = armature.data.bones[bones[0]]
    pose_bone = armature.pose.bones[ik_name]
    ik_bone = armature.data.bones[ik_name]

    # Controls follow the bone that owns the chain (shoulder, pelvic, ...).
    # Parenting them into the chain would create an IK dependency cycle, and
    # parenting them to the armature makes the limb slide like a piston.
    anchor = upper_bone.parent
    anchor_name = anchor.name if anchor is not None else ""

    target_data = chain.get("target") or {}
    target_name = target_data.get("bone")

    if target_name and target_name in armature.data.bones:
        target_local = armature.data.bones[target_name].head_local.copy()
    else:
        target_local = _document_position(armature, document, target_data.get("position"))

        if target_local is None:
            target_local = ik_bone.tail_local.copy()

    label = chain.get("name", ik_name)
    collection = _controls_collection(context)

    target = _empty(
        context,
        armature,
        collection,
        f"{OBJECT_PREFIX}{label}_TARGET",
        target_local,
        max(ik_bone.length * 0.25, 0.02),
    )

    if anchor_name:
        _bone_parent(context, armature, target, anchor_name)

    _remember_rest(target)

    constraint = pose_bone.constraints.new("IK")
    constraint.name = f"{CONSTRAINT_PREFIX}{label}"
    constraint.target = target
    constraint.chain_count = int(chain.get("chain_count", len(bones)))
    constraint.use_stretch = bool(chain.get("use_stretch", False))

    pole_data = chain.get("pole") or {}
    pole_name = pole_data.get("bone")
    pole_bone = armature.data.bones.get(pole_name) if pole_name else None
    control_local = None
    aim_local = None
    pole_size = 0.035

    if pole_bone is not None:
        # The visible control sits exactly on the helper bone, which is where
        # users expect it. The helper itself is almost on the limb axis, so a
        # hidden aim is pushed sideways and the constraint follows it.
        control_local = pole_bone.head_local.copy()
        aim_local = _pole_position(armature, bones, pole_bone)
        pole_size = max(pole_bone.length * 0.45, 0.035)
    elif chain.get("kind") == "spine":
        # No helper exists for the torso, so place a pole in front of the chest.
        control_local = _spine_pole_position(armature, bones)
        aim_local = control_local + SPINE_FORWARD * max(control_local.length * 0.1, 0.05)
        pole_size = max(control_local.length * 0.12, 0.045)

    if control_local is not None and aim_local is not None:
        pole = _empty(
            context,
            armature,
            collection,
            f"{OBJECT_PREFIX}{label}_POLE",
            control_local,
            pole_size,
            display="SINGLE_ARROW",
        )

        direction = aim_local - control_local

        if direction.length > 1e-6:
            pole.rotation_quaternion = direction.normalized().to_track_quat("Z", "Y")

        if anchor_name:
            _bone_parent(context, armature, pole, anchor_name)

        _remember_rest(pole)

        aim = _empty(
            context,
            armature,
            collection,
            f"{OBJECT_PREFIX}{label}_POLE_AIM",
            aim_local,
            max(pole_size * 0.4, 0.01),
            display="PLAIN_AXES",
        )
        _parent_keep_world(context, pole, aim)

        # The aim is an implementation detail. Hide it so it is never confused
        # with the control, but keep it evaluated: the IK constraint needs it.
        aim.hide_select = True
        try:
            aim.hide_set(True)
        except RuntimeError:
            pass

        constraint.pole_target = aim
        angle = chain.get("pole_angle")

        if angle is None and auto_pole_angle:
            angle = _solve_pole_angle(
                context,
                armature,
                constraint,
                bones[0],
                bones[-1],
                aim_local,
            )
        elif angle is None:
            angle = 0.0

        constraint.pole_angle = math.radians(float(angle))
        _store_pole_angle(armature, constraint, angle)
        target["scfile_ik_pole_angle"] = float(angle)
    else:
        constraint.pole_angle = 0.0

    _apply_foot(context, armature, chain, collection, label)
    context.view_layer.update()


def _safe_prop(name: str) -> str:
    return re.sub(r"[^A-Za-z0-9_]", "_", name)


def _widget_merge(parts):
    verts = []
    loops = []
    for part_verts, part_loops in parts:
        offset = len(verts)
        verts.extend(part_verts)
        loops.extend(tuple(index + offset for index in loop) for loop in part_loops)
    return verts, loops


def _widget_ring(radius: float, segments: int = 32, y: float = 0.0):
    verts = []
    for index in range(segments):
        angle = math.tau * index / segments
        verts.append((math.cos(angle) * radius, y, math.sin(angle) * radius))
    return verts, [tuple(range(segments))]


def _widget_line(start, end):
    return [start, end], [(0, 1)]


def _widget_rounded_rect_points(width, height, radius, segments):
    half_width = width * 0.5
    half_height = height * 0.5
    corners = (
        (half_width - radius, half_height - radius, 0.0),
        (-half_width + radius, half_height - radius, math.pi * 0.5),
        (-half_width + radius, -half_height + radius, math.pi),
        (half_width - radius, -half_height + radius, math.pi * 1.5),
    )
    verts = []

    for center_x, center_z, start in corners:
        for index in range(segments + 1):
            angle = start + math.pi * 0.5 * index / segments
            verts.append(
                (
                    center_x + math.cos(angle) * radius,
                    0.0,
                    center_z + math.sin(angle) * radius,
                )
            )

    return verts


def _widget_geometry(shape: str):
    if shape == "root":
        parts = [_widget_ring(0.92, 40)]

        for angle in (0.0, math.pi * 0.5, math.pi, math.pi * 1.5):
            cos_a = math.cos(angle)
            sin_a = math.sin(angle)
            tip = (cos_a * 1.22, 0.0, sin_a * 1.22)
            base_a = (cos_a * 0.98 - sin_a * 0.12, 0.0, sin_a * 0.98 + cos_a * 0.12)
            base_b = (cos_a * 0.98 + sin_a * 0.12, 0.0, sin_a * 0.98 - cos_a * 0.12)
            parts.append(([tip, base_a, base_b], [(0, 1, 2)]))

        parts.append(_widget_line((-0.6, 0.0, 0.0), (0.6, 0.0, 0.0)))
        parts.append(_widget_line((0.0, 0.0, -0.6), (0.0, 0.0, 0.6)))
        return _widget_merge(parts)

    if shape == "pelvis":
        parts = [_widget_ring(1.0, 6)]
        parts.append(_widget_line((-0.55, 0.0, 0.0), (0.55, 0.0, 0.0)))
        parts.append(_widget_line((0.0, 0.0, -0.55), (0.0, 0.0, 0.55)))
        return _widget_merge(parts)

    if shape == "sphere":
        segments = 24
        rings = 12
        verts = []
        loops = []

        for ring in range(1, rings):
            phi = math.pi * ring / rings
            y = math.cos(phi)
            radius = math.sin(phi)

            for segment in range(segments):
                angle = math.tau * segment / segments
                verts.append((math.cos(angle) * radius, y, math.sin(angle) * radius))

        top = len(verts)
        verts.append((0.0, 1.0, 0.0))
        bottom = len(verts)
        verts.append((0.0, -1.0, 0.0))

        for ring in range(rings - 2):
            start = ring * segments
            following = (ring + 1) * segments

            for segment in range(segments):
                nxt = (segment + 1) % segments
                loops.append((start + segment, start + nxt))
                loops.append((following + segment, following + nxt))
                loops.append((start + segment, following + segment))

        last = (rings - 2) * segments

        for segment in range(segments):
            loops.append((top, segment))
            loops.append((bottom, last + segment))

        return verts, loops

    if shape == "fk":
        parts = [_widget_ring(0.92, 36)]
        parts.append(_widget_line((0.0, 0.0, 0.55), (0.0, 0.0, 1.22)))
        parts.append(_widget_line((0.0, 0.0, 0.74), (0.22, 0.0, 0.98)))
        parts.append(_widget_line((0.0, 0.0, 0.74), (-0.22, 0.0, 0.98)))
        return _widget_merge(parts)

    if shape == "foot":
        outline = [
            (-0.38, 0.0, 1.02),
            (0.38, 0.0, 1.02),
            (0.62, 0.0, 0.5),
            (0.48, 0.0, -0.35),
            (0.3, 0.0, -0.9),
            (0.0, 0.0, -1.05),
            (-0.3, 0.0, -0.9),
            (-0.48, 0.0, -0.35),
            (-0.62, 0.0, 0.5),
        ]
        parts = [(outline, [tuple(range(len(outline)))])]
        parts.append(_widget_line((-0.55, 0.0, 0.55), (0.55, 0.0, 0.55)))
        return _widget_merge(parts)

    if shape == "toe":
        verts = [
            (-0.7, 0.0, 0.35),
            (0.7, 0.0, 0.35),
            (0.55, 0.0, -0.35),
            (-0.55, 0.0, -0.35),
        ]
        return verts, [tuple(range(len(verts)))]

    if shape == "head":
        parts = [_widget_ring(0.95, 40)]
        parts.append(_widget_line((0.0, 0.0, -0.55), (0.0, 0.0, 0.55)))
        parts.append(_widget_line((-0.55, 0.0, 0.0), (0.55, 0.0, 0.0)))
        return _widget_merge(parts)

    if shape == "rounded_rect":
        outline = _widget_rounded_rect_points(1.6, 0.9, 0.28, 12)
        return outline, [tuple(range(len(outline)))]

    if shape == "circle":
        segments = 32
        verts = []
        faces = []
        for index in range(segments):
            angle = math.tau * index / segments
            verts.append((math.cos(angle), 0.0, math.sin(angle)))
            verts.append((math.cos(angle) * 0.86, 0.0, math.sin(angle) * 0.86))
        for index in range(segments):
            inner = index * 2
            outer = ((index + 1) % segments) * 2
            faces.append((inner, inner + 1, outer + 1, outer))
        return verts, faces

    if shape == "cube":
        verts = [
            (-1, -1, -1),
            (1, -1, -1),
            (1, 1, -1),
            (-1, 1, -1),
            (-1, -1, 1),
            (1, -1, 1),
            (1, 1, 1),
            (-1, 1, 1),
        ]
        faces = [
            (0, 1, 2, 3),
            (4, 7, 6, 5),
            (0, 4, 5, 1),
            (1, 5, 6, 2),
            (2, 6, 7, 3),
            (3, 7, 4, 0),
        ]
        return verts, faces

    if shape == "arrow":
        segments = 16
        verts = [(0.0, 1.2, 0.0)]
        for index in range(segments):
            angle = math.tau * index / segments
            verts.append((math.cos(angle) * 0.45, -0.4, math.sin(angle) * 0.45))
        faces = []
        for index in range(segments):
            current = 1 + index
            following = 1 + (index + 1) % segments
            faces.append((0, current, following))
            faces.append((current, following, following + segments, current + segments))
        for index in range(segments):
            angle = math.tau * index / segments
            verts.append((math.cos(angle) * 0.45, -0.4, math.sin(angle) * 0.45))
        faces.append(tuple(range(1, segments + 1)))
        return verts, faces

    # diamond
    verts = [
        (0.0, 0.0, 1.0),
        (1.0, 0.0, 0.0),
        (0.0, 1.0, 0.0),
        (-1.0, 0.0, 0.0),
        (0.0, -1.0, 0.0),
        (0.0, 0.0, -1.0),
    ]
    faces = [
        (0, 1, 2),
        (0, 2, 3),
        (0, 3, 4),
        (0, 4, 1),
        (5, 2, 1),
        (5, 3, 2),
        (5, 4, 3),
        (5, 1, 4),
    ]
    return verts, faces


def _widget_object(shape: str) -> bpy.types.Object:
    name = f"{WIDGET_OBJECT_PREFIX}{shape}"
    obj = bpy.data.objects.get(name)

    if obj is not None:
        return obj

    verts, faces = _widget_geometry(shape)
    curve = bpy.data.curves.new(name, "CURVE")
    curve.dimensions = "3D"
    curve.resolution_u = 12
    curve.bevel_depth = 0.04
    curve.bevel_resolution = 3
    curve.use_fill_caps = True

    for face in faces:
        if len(face) < 2:
            continue

        spline = curve.splines.new("POLY")
        spline.points.add(len(face) - 1)

        for point, index in zip(spline.points, face):
            x, y, z = verts[index]
            point.co = (x, y, z, 1.0)

        spline.use_cyclic_u = len(face) > 2

    obj = bpy.data.objects.new(name, curve)
    collection = bpy.data.collections.get(WIDGET_COLLECTION)

    if collection is None:
        collection = bpy.data.collections.new(WIDGET_COLLECTION)
        bpy.context.scene.collection.children.link(collection)
        collection.hide_viewport = True

    collection.objects.link(obj)
    obj.hide_select = True
    obj.hide_render = True
    return obj


def _assign_widget(pose_bone: bpy.types.PoseBone, shape: str, scale: float) -> None:
    pose_bone.custom_shape = _widget_object(shape)
    pose_bone.use_custom_shape_bone_size = False
    pose_bone.custom_shape_scale_xyz = (scale, scale, scale)
    pose_bone.custom_shape_translation = (0.0, 0.0, 0.0)


def _plan_full_rig(armature: bpy.types.Object, document: dict) -> dict:
    """Work out where every control bone goes before entering Edit mode."""

    bones = armature.data.bones
    names = set(bones.keys())
    chains = [chain for chain in document.get("chains", []) if chain.get("bones")]

    pelvis_name = document.get("pelvis")
    pelvis_bone = bones.get(pelvis_name) if pelvis_name else None
    root_bone = bones.get("root")

    if root_bone is not None:
        root_head = root_bone.head_local.copy()
        root_direction = root_bone.tail_local - root_bone.head_local
        root_length = max(root_bone.length, 0.1)
    elif pelvis_bone is not None:
        root_head = pelvis_bone.head_local.copy()
        root_direction = pelvis_bone.tail_local - pelvis_bone.head_local
        root_length = max(pelvis_bone.length, 0.1)
    else:
        root_head = Vector((0.0, 0.0, 0.0))
        root_direction = Vector((0.0, 0.0, 1.0))
        root_length = 0.1

    if root_direction.length < 1e-6:
        root_direction = Vector((0.0, 1.0, 0.0))

    root_direction.normalize()
    plan = {
        "root": (root_head, root_head + root_direction * root_length),
        "root_bone": root_bone.name if root_bone is not None else None,
        "pelvis": None,
        "chains": [],
        "shoulders": [],
        "head": None,
        "deform": [],
    }

    if pelvis_bone is not None:
        direction = pelvis_bone.tail_local - pelvis_bone.head_local
        if direction.length < 1e-6:
            direction = root_direction

        plan["pelvis"] = (
            pelvis_bone.head_local.copy(),
            pelvis_bone.head_local + direction.normalized() * max(pelvis_bone.length, 0.05),
        )

    used: set[str] = set()
    shoulders: dict[str, dict] = {}

    for chain in chains:
        chain_bones = [name for name in chain.get("bones", []) if name in names]

        if len(chain_bones) < 2:
            continue

        upper = bones[chain_bones[0]]
        lower = bones[chain_bones[-1]]
        label = chain.get("name") or lower.name
        target_data = chain.get("target") or {}
        target_name = target_data.get("bone")
        target_bone = bones.get(target_name) if target_name else None

        if target_bone is not None:
            head = target_bone.head_local.copy()
            direction = target_bone.tail_local - target_bone.head_local
            length = max(target_bone.length, 0.05)
        else:
            mapped = _document_position(armature, document, target_data.get("position"))
            head = mapped if mapped is not None else lower.tail_local.copy()
            direction = head - lower.head_local
            length = max(lower.length, 0.05)

        if direction.length < 1e-6:
            direction = Vector((0.0, 1.0, 0.0))

        direction.normalize()

        anchor = chain.get("anchor")

        if anchor not in names or anchor in chain_bones:
            anchor = upper.parent.name if upper.parent is not None else None

        if anchor not in names:
            anchor = pelvis_name if pelvis_name in names else None

        # The torso is driven as a plain FK control chain, like Mixamo rigs.
        # A two-bone IK chain with a synthetic pole twists the spine and makes
        # chest rotation unpredictable.
        is_fk_mode = chain.get("kind") == "spine"
        target_control = None if is_fk_mode else f"{CONTROL_BONE_PREFIX}{label}-IK"
        control_parent = None if is_fk_mode else f"{CONTROL_BONE_PREFIX}root"
        target_tail = head + direction * max(length * 0.6, 0.04)

        pole_control = None
        pole_head = None
        pole_tail = None
        pole_name = (chain.get("pole") or {}).get("bone")
        pole_bone = bones.get(pole_name) if pole_name else None

        if is_fk_mode:
            pole_direction = Vector((0.0, 1.0, 0.0))
        elif pole_bone is not None:
            pole_head = _pole_position(armature, chain_bones, pole_bone)
            pole_direction = lower.head_local - pole_head
            if pole_direction.length < 1e-6:
                pole_direction = pole_bone.tail_local - pole_bone.head_local
        elif chain.get("kind") == "spine":
            pole_head = _spine_pole_position(armature, chain_bones)
            pole_direction = SPINE_FORWARD.copy()
        else:
            pole_direction = Vector((0.0, 1.0, 0.0))

        if not is_fk_mode and pole_head is not None:
            if pole_direction.length < 1e-6:
                pole_direction = Vector((0.0, 1.0, 0.0))
            pole_control = f"{CONTROL_BONE_PREFIX}{label}-POLE"
            pole_tail = pole_head + pole_direction.normalized() * max(lower.length * 0.6, 0.05)

        foot = None
        toe = None

        if not is_fk_mode and target_bone is not None and "foot" in target_bone.name.lower():
            foot_direction = target_bone.tail_local - target_bone.head_local

            if foot_direction.length < 1e-6:
                foot_direction = direction
            else:
                foot_direction.normalize()

            foot_head = target_bone.head_local + foot_direction * (target_bone.length * 0.35)
            foot = (
                f"{CONTROL_BONE_PREFIX}{label}-FOOT",
                foot_head,
                foot_head + foot_direction * max(target_bone.length * 0.5, 0.04),
                chain_bones[-1],
            )

            toe_bone = _toe_bone(armature, target_bone.name)

            if toe_bone is not None:
                toe_direction = toe_bone.tail_local - toe_bone.head_local
                if toe_direction.length < 1e-6:
                    toe_direction = foot_direction
                else:
                    toe_direction.normalize()

                toe_head = toe_bone.head_local + toe_direction * (toe_bone.length * 0.35)
                toe = (
                    f"{CONTROL_BONE_PREFIX}{label}-TOE",
                    toe_head,
                    toe_head + toe_direction * max(toe_bone.length * 0.5, 0.03),
                    target_bone.name,
                )

        fk_controls = []
        fk_bones = list(chain_bones)

        if is_fk_mode and target_name and target_name in names and target_name not in fk_bones:
            fk_bones.append(target_name)

        if is_fk_mode:
            fk_root = f"{CONTROL_BONE_PREFIX}pelvis" if plan.get("pelvis") is not None else f"{CONTROL_BONE_PREFIX}root"
        else:
            fk_root = anchor

        for index, bone_name in enumerate(fk_bones):
            fk_parent = fk_root if index == 0 else fk_controls[index - 1][0]
            fk_controls.append(
                (
                    f"{CONTROL_BONE_PREFIX}{label}-FK-{bone_name}",
                    bones[bone_name].matrix_local.copy(),
                    fk_parent,
                    bone_name,
                )
            )

        plan["chains"].append(
            {
                "chain": chain,
                "label": label,
                "bones": chain_bones,
                "target_name": target_name,
                "mode": "fk" if is_fk_mode else "ik",
                "control_parent": control_parent,
                "target_control": target_control,
                "target_head": head,
                "target_tail": target_tail,
                "anchor": anchor,
                "pole_control": pole_control,
                "pole_head": pole_head,
                "pole_tail": pole_tail,
                "pole_position": pole_head,
                "foot": foot,
                "toe": toe,
                "fk": fk_controls,
            }
        )
        used.update(chain_bones)

        if target_name:
            used.add(target_name)
        if (chain.get("pole") or {}).get("bone"):
            used.add(chain["pole"]["bone"])

        if chain.get("kind") == "arm" and anchor and anchor in names:
            anchor_key = anchor.casefold()

            if "shoulder" in anchor_key or "clavicle" in anchor_key:
                shoulder = bones[anchor]
                side = chain.get("side") or label.rsplit(".", 1)[-1]
                shoulders.setdefault(
                    anchor,
                    {
                        "bone": anchor,
                        "control": f"{CONTROL_BONE_PREFIX}shoulder-{_safe_prop(str(side))}",
                        "matrix": shoulder.matrix_local.copy(),
                        "parent": shoulder.parent.name if shoulder.parent is not None else None,
                    },
                )

    plan["shoulders"] = list(shoulders.values())

    head_bone = next(
        (bone for bone in bones if "head" in bone.name.lower() and bone.name not in used and bone.name != pelvis_name),
        None,
    )

    if head_bone is not None:
        direction = head_bone.tail_local - head_bone.head_local
        if direction.length < 1e-6:
            direction = Vector((0.0, 0.0, 1.0))
        else:
            direction.normalize()

        plan["head"] = (
            f"{CONTROL_BONE_PREFIX}head",
            head_bone.head_local.copy(),
            head_bone.head_local + direction * max(head_bone.length, 0.05),
            head_bone.parent.name if head_bone.parent is not None else None,
            head_bone.name,
        )
        used.add(head_bone.name)

    plan["used"] = used
    return plan


def _create_control(
    edit_bones,
    name: str,
    head: Vector,
    tail: Vector,
    parent_name: str | None,
    deferred: dict[str, bpy.types.EditBone],
) -> bpy.types.EditBone:
    bone = edit_bones.get(name)

    if bone is None:
        bone = edit_bones.new(name)

    if (tail - head).length < 1e-4:
        tail = head + Vector((0.0, 0.0, 0.05))

    bone.head = head
    bone.tail = tail
    bone.use_deform = False
    bone.use_connect = False

    parent = edit_bones.get(parent_name) if parent_name else None

    if parent is None and parent_name in deferred:
        parent = deferred[parent_name]

    if parent is not None and parent != bone:
        bone.parent = parent

    return bone


def _create_control_from_matrix(
    edit_bones,
    name: str,
    matrix: Matrix,
    parent_name: str | None,
) -> bpy.types.EditBone:
    """Create an FK control that matches a deform bone's rest transform."""

    bone = edit_bones.get(name)

    if bone is None:
        bone = edit_bones.new(name)

    bone.use_deform = False
    bone.use_connect = False

    parent = edit_bones.get(parent_name) if parent_name else None

    if parent is not None and parent != bone:
        bone.parent = parent

    bone.matrix = matrix
    return bone


def _remove_unused_widgets() -> None:
    """Delete widget objects no armature uses as a custom control shape.

    Widgets are shared by shape name across all rigs, so they must only be
    removed once no control bone references them. Deleting them per-armature
    would make every other model lose its control shapes.
    """

    used = {
        pose_bone.custom_shape.name
        for armature in bpy.data.objects
        if armature.type == "ARMATURE"
        for pose_bone in armature.pose.bones
        if pose_bone.custom_shape is not None
    }

    for obj in list(bpy.data.objects):
        if obj.name.startswith(WIDGET_OBJECT_PREFIX) and obj.name not in used:
            bpy.data.objects.remove(obj, do_unlink=True)

    collection = bpy.data.collections.get(WIDGET_COLLECTION)

    if collection is not None and not collection.objects:
        bpy.data.collections.remove(collection)


def _remove_full_rig(armature: bpy.types.Object) -> None:
    """Delete control bones and widgets created by a previous generation."""

    collection = bpy.data.collections.get(CONTROL_COLLECTION)

    if collection is not None and not collection.objects:
        bpy.data.collections.remove(collection)

    names = [bone.name for bone in armature.data.bones if bone.name.startswith((CONTROL_BONE_PREFIX, MECH_BONE_PREFIX))]

    if names:
        active = bpy.context.view_layer.objects.active
        was_edit = armature.mode == "EDIT"

        if not was_edit:
            for obj in bpy.context.selected_objects:
                obj.select_set(False)
            armature.select_set(True)
            bpy.context.view_layer.objects.active = armature
            bpy.ops.object.mode_set(mode="EDIT")

        edit_bones = armature.data.edit_bones

        for name in names:
            bone = edit_bones.get(name)
            if bone is not None:
                edit_bones.remove(bone)

        if not was_edit:
            bpy.ops.object.mode_set(mode="OBJECT")
            bpy.context.view_layer.objects.active = active

    for name in (CONTROL_BONE_COLLECTION, MECH_BONE_COLLECTION, DEFORM_BONE_COLLECTION):
        bone_collection = armature.data.collections.get(name)
        if bone_collection is not None:
            armature.data.collections.remove(bone_collection)

    for key in list(armature.keys()):
        if key.startswith(RIG_FK_PREFIX) or key in (RIG_MARKER, RIG_CHAINS_PROPERTY):
            del armature[key]

    _remove_unused_widgets()


def _add_fk_driver(armature: bpy.types.Object, constraint, chain_name: str) -> None:
    """Expose a per-chain IK influence value that can be animated."""

    prop = f"{RIG_FK_PREFIX}{_safe_prop(chain_name)}"

    if prop not in armature:
        armature[prop] = 1.0

    try:
        driver = constraint.driver_add("influence").driver
        driver.type = "SCRIPTED"
        variable = driver.variables.new()
        variable.name = "ik"
        variable.type = "SINGLE_PROP"
        variable.targets[0].id = armature
        variable.targets[0].data_path = f'["{prop}"]'
        driver.expression = "ik"
    except Exception:
        pass


def _add_fk_influence_driver(
    armature: bpy.types.Object,
    constraint,
    chain_name: str,
) -> None:
    """Drive a Copy Transforms influence with ``1 - ik`` for the chain."""

    prop = f"{RIG_FK_PREFIX}{_safe_prop(chain_name)}"

    if prop not in armature:
        armature[prop] = 1.0

    try:
        driver = constraint.driver_add("influence").driver
        driver.type = "SCRIPTED"
        variable = driver.variables.new()
        variable.name = "ik"
        variable.type = "SINGLE_PROP"
        variable.targets[0].id = armature
        variable.targets[0].data_path = f'["{prop}"]'
        driver.expression = "1 - ik"
    except Exception:
        pass


def _fk_property(armature: bpy.types.Object, constraint) -> str | None:
    label = constraint.name[len(CONSTRAINT_PREFIX) :]
    prop = f"{RIG_FK_PREFIX}{_safe_prop(label)}"
    return prop if prop in armature else None


def _constraint_enabled(armature: bpy.types.Object, constraint) -> bool:
    prop = _fk_property(armature, constraint)

    if prop is not None and float(armature.get(prop, 1.0)) <= 0.5:
        return False

    return bool(constraint.enabled)


def _set_constraint_enabled(
    armature: bpy.types.Object,
    constraint,
    enabled: bool,
) -> None:
    prop = _fk_property(armature, constraint)

    if prop is not None:
        armature[prop] = 1.0 if enabled else 0.0

    constraint.enabled = enabled


def _pelvis_follow_bones(armature: bpy.types.Object, pelvis_name: str, root_name: str | None) -> list[str]:
    bone = armature.data.bones.get(pelvis_name)

    if bone is None:
        return []

    names = [bone.name]
    parent = bone.parent

    if parent is None or parent.name == root_name:
        return names

    key = parent.name.casefold()

    if "pelvic" in key or "pelvis" in key or "hip" in key:
        names.append(parent.name)

    return names


def _apply_full_rig_constraints(
    context: bpy.types.Context,
    armature: bpy.types.Object,
    document: dict,
    plan: dict,
    *,
    auto_pole_angle: bool,
) -> None:
    pose_bones = armature.pose.bones
    pelvis_name = document.get("pelvis")
    root_name = plan.get("root_bone")

    if root_name and root_name in pose_bones and root_name != pelvis_name:
        constraint = pose_bones[root_name].constraints.new("COPY_TRANSFORMS")
        constraint.name = ROOT_CONSTRAINT_NAME
        constraint.target = armature
        constraint.subtarget = f"{CONTROL_BONE_PREFIX}root"
        constraint.target_space = "WORLD"
        constraint.owner_space = "WORLD"
        constraint.mix_mode = "REPLACE"

    if pelvis_name and plan.get("pelvis") is not None and pelvis_name in pose_bones:
        control = f"{CONTROL_BONE_PREFIX}pelvis"

        for bone_name in _pelvis_follow_bones(armature, pelvis_name, root_name):
            if bone_name not in pose_bones:
                continue

            constraint = pose_bones[bone_name].constraints.new("COPY_TRANSFORMS")
            constraint.name = (
                PELVIS_CONSTRAINT_NAME
                if bone_name == pelvis_name
                else f"{PELVIS_CONSTRAINT_NAME}_{_safe_prop(bone_name)}"
            )
            constraint.target = armature
            constraint.subtarget = control
            constraint.target_space = "WORLD"
            constraint.owner_space = "WORLD"
            constraint.mix_mode = "REPLACE"

    for shoulder in plan.get("shoulders", []):
        bone_name = shoulder["bone"]

        if bone_name not in pose_bones:
            continue

        constraint = pose_bones[bone_name].constraints.new("COPY_TRANSFORMS")
        constraint.name = f"{CONSTRAINT_PREFIX}shoulder_{_safe_prop(shoulder['control'])}"
        constraint.target = armature
        constraint.subtarget = shoulder["control"]
        constraint.target_space = "WORLD"
        constraint.owner_space = "WORLD"
        constraint.mix_mode = "REPLACE"

    for entry in plan["chains"]:
        chain = entry["chain"]
        bones = entry["bones"]

        if entry.get("mode") == "fk":
            for fk_name, _matrix, _parent, deform_name in entry.get("fk", []):
                if deform_name not in pose_bones:
                    continue

                transform = pose_bones[deform_name].constraints.new("COPY_TRANSFORMS")
                transform.name = f"{CONSTRAINT_PREFIX}fk_{_safe_prop(entry['label'])}_{deform_name}"
                transform.target = armature
                transform.subtarget = fk_name
                transform.target_space = "WORLD"
                transform.owner_space = "WORLD"
                transform.mix_mode = "REPLACE"

            continue

        ik_name = chain.get("ik_bone")

        if ik_name not in pose_bones:
            continue

        pose_bone = pose_bones[ik_name]
        constraint = pose_bone.constraints.new("IK")
        constraint.name = f"{CONSTRAINT_PREFIX}{entry['label']}"
        constraint.target = armature
        constraint.subtarget = entry["target_control"]
        constraint.chain_count = int(chain.get("chain_count", len(bones)))
        constraint.use_stretch = bool(chain.get("use_stretch", False))

        pole_control = entry.get("pole_control")

        if pole_control is not None:
            constraint.pole_target = armature
            constraint.pole_subtarget = pole_control
            angle = chain.get("pole_angle")

            if angle is None and auto_pole_angle:
                angle = _solve_pole_angle(
                    context,
                    armature,
                    constraint,
                    bones[0],
                    bones[-1],
                    entry["pole_position"],
                )
            elif angle is None:
                angle = 0.0

            constraint.pole_angle = math.radians(float(angle))
            _store_pole_angle(armature, constraint, angle)
        else:
            constraint.pole_angle = 0.0

        _add_fk_driver(armature, constraint, entry["label"])

        for fk_name, _matrix, _parent, deform_name in entry.get("fk", []):
            if deform_name not in pose_bones:
                continue

            transform = pose_bones[deform_name].constraints.new("COPY_TRANSFORMS")
            transform.name = f"{CONSTRAINT_PREFIX}fk_{_safe_prop(entry['label'])}_{deform_name}"
            transform.target = armature
            transform.subtarget = fk_name
            transform.target_space = "WORLD"
            transform.owner_space = "WORLD"
            transform.mix_mode = "REPLACE"
            _add_fk_influence_driver(armature, transform, entry["label"])

        target_name = entry.get("target_name")

        for key in ("foot", "toe"):
            data = entry.get(key)

            if data is None:
                continue

            control_name, _head, _tail, _parent = data

            if key == "foot":
                bone_name = target_name
            else:
                toe = _toe_bone(armature, target_name) if target_name else None
                bone_name = toe.name if toe is not None else None

            if bone_name is None or bone_name not in pose_bones:
                continue

            prefix = FOOT_CONSTRAINT_PREFIX if key == "foot" else TOE_CONSTRAINT_PREFIX
            constraint = pose_bones[bone_name].constraints.new("COPY_ROTATION")
            constraint.name = f"{prefix}{entry['label']}"
            constraint.target = armature
            constraint.subtarget = control_name
            constraint.target_space = "WORLD"
            constraint.owner_space = "WORLD"
            constraint.mix_mode = "REPLACE"

    head = plan.get("head")

    if head is not None:
        control_name, _head, _tail, _parent, bone_name = head

        if bone_name in pose_bones:
            constraint = pose_bones[bone_name].constraints.new("COPY_ROTATION")
            constraint.name = f"{CONSTRAINT_PREFIX}head"
            constraint.target = armature
            constraint.subtarget = control_name
            constraint.target_space = "WORLD"
            constraint.owner_space = "WORLD"
            constraint.mix_mode = "REPLACE"

    context.view_layer.update()


def _decorate_full_rig(
    context: bpy.types.Context,
    armature: bpy.types.Object,
    document: dict,
    *,
    hide_deform: bool,
) -> None:
    deform = _bone_collection(armature, DEFORM_BONE_COLLECTION)
    controls = _bone_collection(armature, CONTROL_BONE_COLLECTION)
    mechanism = _bone_collection(armature, MECH_BONE_COLLECTION)

    if hasattr(armature.data, "show_bone_colors"):
        armature.data.show_bone_colors = True

    for bone in armature.data.bones:
        if bone.name.startswith((CONTROL_BONE_PREFIX, MECH_BONE_PREFIX)):
            continue

        _assign_bone(deform, bone)

    for bone in armature.data.bones:
        if bone.name.startswith(CONTROL_BONE_PREFIX):
            _assign_bone(controls, bone)
            _set_bone_color(bone, COLOR_CONTROL)
        elif bone.name.startswith(MECH_BONE_PREFIX):
            _assign_bone(mechanism, bone)
            _set_bone_color(bone, COLOR_MECH)

    deform.is_visible = not hide_deform

    helper_bones = set(_helper_names(armature, document))

    for name in helper_bones:
        bone = armature.data.bones.get(name)

        if bone is None:
            continue

        _remember_bone(bone)
        bone.hide = True
        bone.hide_select = True
        pose_bone = armature.pose.bones.get(name)

        if pose_bone is not None:
            _lock_pose_bone(pose_bone)

    context.view_layer.update()


def _generate_full_rig(
    context: bpy.types.Context,
    armature: bpy.types.Object,
    document: dict,
    *,
    auto_pole_angle: bool = True,
    fix_lengths: bool = True,
    widgets: bool = True,
    hide_deform: bool = True,
) -> int:
    """Build a complete, animator-friendly control rig on the armature."""

    chains = [chain for chain in document.get("chains", []) if chain.get("bones")]

    if fix_lengths and chains:
        _fix_lengths(context, armature, chains, document)

    plan = _plan_full_rig(armature, document)

    active = context.view_layer.objects.active
    was_edit = armature.mode == "EDIT"

    if not was_edit:
        for obj in context.selected_objects:
            obj.select_set(False)
        armature.select_set(True)
        context.view_layer.objects.active = armature
        bpy.ops.object.mode_set(mode="EDIT")

    edit_bones = armature.data.edit_bones
    deferred: dict[str, bpy.types.EditBone] = {}

    try:
        root_name = f"{CONTROL_BONE_PREFIX}root"
        root_head, root_tail = plan["root"]
        deferred[root_name] = _create_control(edit_bones, root_name, root_head, root_tail, None, deferred)

        pelvis_control = None

        if plan.get("pelvis") is not None:
            pelvis_control = f"{CONTROL_BONE_PREFIX}pelvis"
            head, tail = plan["pelvis"]
            deferred[pelvis_control] = _create_control(edit_bones, pelvis_control, head, tail, root_name, deferred)

        for shoulder in plan.get("shoulders", []):
            parent_name = shoulder.get("parent")
            deferred[shoulder["control"]] = _create_control_from_matrix(
                edit_bones,
                shoulder["control"],
                shoulder["matrix"],
                parent_name if parent_name in edit_bones else root_name,
            )

        for entry in plan["chains"]:
            anchor = entry["anchor"]
            parent = anchor if anchor in edit_bones else root_name
            control_parent = entry.get("control_parent")
            target_control = entry["target_control"]

            if target_control is not None:
                deferred[target_control] = _create_control(
                    edit_bones,
                    target_control,
                    entry["target_head"],
                    entry["target_tail"],
                    control_parent or parent,
                    deferred,
                )

            pole_control = entry.get("pole_control")

            if pole_control is not None:
                deferred[pole_control] = _create_control(
                    edit_bones,
                    pole_control,
                    entry["pole_head"],
                    entry["pole_tail"],
                    control_parent or parent,
                    deferred,
                )

            for fk_name, fk_matrix, fk_parent, _bone_name in entry.get("fk", []):
                deferred[fk_name] = _create_control_from_matrix(
                    edit_bones,
                    fk_name,
                    fk_matrix,
                    fk_parent if fk_parent in edit_bones else parent,
                )

            for key in ("foot", "toe"):
                data = entry.get(key)

                if data is None:
                    continue

                name, head, tail, parent_name = data
                deferred[name] = _create_control(
                    edit_bones,
                    name,
                    head,
                    tail,
                    parent_name if parent_name in edit_bones else parent,
                    deferred,
                )

        head = plan.get("head")

        if head is not None:
            name, head_position, tail_position, parent_name, _target = head
            deferred[name] = _create_control(
                edit_bones,
                name,
                head_position,
                tail_position,
                parent_name if parent_name in edit_bones else root_name,
                deferred,
            )
    finally:
        if not was_edit:
            bpy.ops.object.mode_set(mode="OBJECT")
            context.view_layer.objects.active = active

    context.view_layer.update()

    _apply_full_rig_constraints(
        context,
        armature,
        document,
        plan,
        auto_pole_angle=auto_pole_angle,
    )

    if widgets:
        _assign_rig_widgets(armature, plan)

    _lock_spine_fk_locations(armature, plan)
    _decorate_full_rig(context, armature, document, hide_deform=hide_deform)

    armature[RIG_MARKER] = True
    armature[RIG_CHAINS_PROPERTY] = [entry["label"] for entry in plan["chains"]]

    _apply_jiggle(context, armature, document)

    generated = 1 + len(plan["chains"]) + len(plan.get("shoulders", []))

    for entry in plan["chains"]:
        generated += len(entry.get("fk", []))
        generated += sum(1 for key in ("foot", "toe") if entry.get(key))

    return generated


def _lock_spine_fk_locations(armature: bpy.types.Object, plan: dict) -> None:
    """Keep the pelvis as the only body mover; spine controls only rotate."""

    for entry in plan["chains"]:
        if entry.get("mode") != "fk":
            continue

        for fk_name, _matrix, _parent, _bone in entry.get("fk", []):
            pose_bone = armature.pose.bones.get(fk_name)

            if pose_bone is not None:
                pose_bone.lock_location = (True, True, True)


def _assign_rig_widgets(armature: bpy.types.Object, plan: dict) -> None:
    pose_bones = armature.pose.bones

    def assign(name: str, shape: str, scale: float) -> None:
        pose_bone = pose_bones.get(name)

        if pose_bone is not None:
            _assign_widget(pose_bone, shape, scale)

    if f"{CONTROL_BONE_PREFIX}root" in pose_bones:
        assign(f"{CONTROL_BONE_PREFIX}root", "root", 0.09)

    if f"{CONTROL_BONE_PREFIX}pelvis" in pose_bones:
        assign(f"{CONTROL_BONE_PREFIX}pelvis", "pelvis", 0.075)

    for shoulder in plan.get("shoulders", []):
        assign(shoulder["control"], "rounded_rect", 0.05)

    for entry in plan["chains"]:
        is_limb = entry["chain"].get("kind") != "spine"

        if entry.get("target_control"):
            assign(entry["target_control"], "rounded_rect" if is_limb else "sphere", 0.06)

        if entry.get("pole_control"):
            assign(entry["pole_control"], "diamond", 0.045)

        for fk_name, _matrix, _parent, _bone in entry.get("fk", []):
            assign(fk_name, "rounded_rect" if is_limb else "fk", 0.04)

        for key in ("foot", "toe"):
            data = entry.get(key)

            if data is not None:
                assign(data[0], "rounded_rect", 0.045)

    head = plan.get("head")

    if head is not None:
        assign(head[0], "head", 0.06)

    armature.show_in_front = True


class SCFILE_OT_quick_ik(bpy.types.Operator):
    """Detect IK chains on the selected armature and create IK constraints"""

    bl_idname = "scfile.quick_ik"
    bl_label = "SCFile Quick IK"
    bl_options = {"REGISTER", "UNDO"}

    auto_pole_angle: bpy.props.BoolProperty(
        name="Auto pole angle",
        description="Solve the pole angle that bends the chain towards the pole helper",
        default=True,
    )
    fix_lengths: bpy.props.BoolProperty(
        name="Fix bone lengths",
        description="Align chain bones with the real joints from the detected skeleton",
        default=True,
    )
    clear_existing: bpy.props.BoolProperty(
        name="Replace previous setup",
        description="Remove constraints and empties created by a previous import",
        default=True,
    )
    color_bones: bpy.props.BoolProperty(
        name="Colour bones",
        description="Colour IK-driven, target and helper bones by role",
        default=True,
    )
    hide_helpers: bpy.props.BoolProperty(
        name="Hide helpers",
        description="Hide helper and scaler bones that IK drives",
        default=True,
    )

    def execute(self, context: bpy.types.Context):
        try:
            armature = _find_armature(context, "")
            document = _document(armature) or _detect(armature)

            if context.object is not None and context.object.mode != "OBJECT":
                bpy.ops.object.mode_set(mode="OBJECT")

            if self.clear_existing:
                _clear(armature)

            context.scene["scfile_ik_report"] = ""
            armature["scfile_ik_document"] = json.dumps(document, ensure_ascii=False)

            chains = document.get("chains", [])

            if self.fix_lengths and chains:
                _fix_lengths(context, armature, chains, document)

            created = 0
            pelvis_name = document.get("pelvis")

            if pelvis_name and _apply_pelvis(context, armature, pelvis_name, _controls_collection(context)):
                created += 1

            for chain in chains:
                try:
                    _apply_chain(
                        context,
                        armature,
                        chain,
                        document,
                        auto_pole_angle=self.auto_pole_angle,
                    )
                    created += 1
                except ValueError as error:
                    self.report({"WARNING"}, str(error))

            if chains or pelvis_name:
                _decorate(
                    context,
                    armature,
                    document,
                    color=self.color_bones,
                    hide_helpers=self.hide_helpers,
                )

            _apply_jiggle(context, armature, document)

            context.view_layer.update()
            self.report({"INFO"}, f"Created {created} IK control(s) on {armature.name}.")

        except Exception as error:
            self.report({"ERROR"}, str(error))
            return {"CANCELLED"}

        return {"FINISHED"}


class SCFILE_OT_generate_rig(bpy.types.Operator):
    """Generate a complete rigify-style control rig from the selected armature.

    Unlike ``Quick IK`` (empties), this builds real control bones with custom
    shapes, bone collections, an IK/FK influence channel per chain, pole
    controls, pelvis/root controls and foot/toe handles.
    """

    bl_idname = "scfile.generate_rig"
    bl_label = "Generate Full Rig"
    bl_options = {"REGISTER", "UNDO"}

    auto_pole_angle: bpy.props.BoolProperty(
        name="Auto pole angle",
        description="Solve the pole angle that keeps elbows and knees on the helper side",
        default=True,
    )
    fix_lengths: bpy.props.BoolProperty(
        name="Fix bone lengths",
        description="Align chain bones with the real joints from the detected skeleton",
        default=True,
    )
    clear_existing: bpy.props.BoolProperty(
        name="Replace previous rig",
        description="Remove a previous quick-IK or full-rig setup",
        default=True,
    )
    widgets: bpy.props.BoolProperty(
        name="Custom shapes",
        description="Give the controls rigify-style custom bone shapes",
        default=True,
    )
    hide_deform: bpy.props.BoolProperty(
        name="Hide deform bones",
        description="Put the original bones in a hidden bone collection",
        default=True,
    )

    def execute(self, context: bpy.types.Context):
        try:
            armature = _find_armature(context, "")
            document = _document(armature) or _detect(armature)

            if context.object is not None and context.object.mode != "OBJECT":
                bpy.ops.object.mode_set(mode="OBJECT")

            if self.clear_existing:
                _clear(armature)
            else:
                _remove_full_rig(armature)

            context.scene["scfile_ik_report"] = ""
            armature["scfile_ik_document"] = json.dumps(document, ensure_ascii=False)

            created = _generate_full_rig(
                context,
                armature,
                document,
                auto_pole_angle=self.auto_pole_angle,
                fix_lengths=self.fix_lengths,
                widgets=self.widgets,
                hide_deform=self.hide_deform,
            )

            self.report({"INFO"}, f"Generated full rig on {armature.name} ({created} controls).")
        except Exception as error:
            self.report({"ERROR"}, str(error))
            return {"CANCELLED"}

        return {"FINISHED"}


class SCFILE_OT_rebuild_rig(bpy.types.Operator):
    """Regenerate the full rig from the current armature."""

    bl_idname = "scfile.rebuild_rig"
    bl_label = "Rebuild Full Rig"
    bl_options = {"REGISTER", "UNDO"}

    def execute(self, context: bpy.types.Context):
        try:
            armature = _find_armature(context, "")
            document = _detect(armature)

            if context.object is not None and context.object.mode != "OBJECT":
                bpy.ops.object.mode_set(mode="OBJECT")

            _clear(armature)
            armature["scfile_ik_document"] = json.dumps(document, ensure_ascii=False)
            created = _generate_full_rig(context, armature, document)
            self.report({"INFO"}, f"Rebuilt full rig on {armature.name} ({created} controls).")
        except Exception as error:
            self.report({"ERROR"}, str(error))
            return {"CANCELLED"}

        return {"FINISHED"}


class SCFILE_OT_toggle_deform(bpy.types.Operator):
    """Show or hide the deform bones generated by the full rig."""

    bl_idname = "scfile.toggle_deform"
    bl_label = "Show/Hide Deform Bones"
    bl_options = {"REGISTER", "UNDO"}

    def execute(self, context: bpy.types.Context):
        armature = _find_armature(context, "")
        collection = armature.data.collections.get(DEFORM_BONE_COLLECTION)

        if collection is None:
            self.report({"WARNING"}, "Generate the full rig first.")
            return {"CANCELLED"}

        collection.is_visible = not collection.is_visible
        state = "visible" if collection.is_visible else "hidden"
        self.report({"INFO"}, f"Deform bones are now {state}.")
        return {"FINISHED"}


class SCFILE_OT_toggle_ik(bpy.types.Operator):
    """Toggle IK for the selected chain, or for every chain on the armature.

    IK drives the chain bones, so rotating them by hand has no effect while it
    is active. Disabling it lets you pose the limb in FK; enabling it again
    snaps the target onto the current limb tip, so the pose does not jump.
    """

    bl_idname = "scfile.toggle_ik"
    bl_label = "Toggle IK"
    bl_options = {"REGISTER", "UNDO"}

    all_chains: bpy.props.BoolProperty(
        name="All chains",
        description="Toggle every IK chain on the armature",
        default=False,
    )
    chain_name: bpy.props.StringProperty(
        name="Chain",
        description="Toggle this chain instead of the active bone",
        default="",
    )

    def execute(self, context: bpy.types.Context):
        armature = _find_armature(context, "")
        pairs = _resolve_pairs(
            context,
            armature,
            self.chain_name,
            self.all_chains,
            fallback_all=False,
        )

        if not pairs:
            self.report({"WARNING"}, "Select a chain bone (forearm or calf) first.")
            return {"CANCELLED"}

        enabling = any(not _constraint_enabled(armature, constraint) for _, constraint in pairs)

        if enabling:
            # Snap only the chains that are about to be enabled. Already
            # enabled chains already have their target on the limb tip.
            _snap_pairs(
                context,
                armature,
                [
                    (pose_bone, constraint)
                    for pose_bone, constraint in pairs
                    if not _constraint_enabled(armature, constraint)
                ],
            )
        else:
            # Keep the visible pose when handing control over to the FK bones.
            _snap_fk_to_pose(context, armature, pairs)

        for _, constraint in pairs:
            _set_constraint_enabled(armature, constraint, enabling)

        state = "enabled" if enabling else "disabled"
        self.report({"INFO"}, f"IK {state} for {len(pairs)} chain(s).")
        return {"FINISHED"}


class SCFILE_OT_snap_ik_targets(bpy.types.Operator):
    """Move the IK targets onto the current limb tips.

    Use it after posing a chain in FK: the targets follow the pose, so enabling
    IK afterwards does not snap the limb back to its old goal.
    """

    bl_idname = "scfile.snap_ik_targets"
    bl_label = "Snap IK Targets to Pose"
    bl_options = {"REGISTER", "UNDO"}

    all_chains: bpy.props.BoolProperty(name="All chains", default=False)
    chain_name: bpy.props.StringProperty(name="Chain", default="")

    def execute(self, context: bpy.types.Context):
        armature = _find_armature(context, "")
        pairs = _resolve_pairs(context, armature, self.chain_name, self.all_chains)

        if not pairs:
            self.report({"WARNING"}, "No IK chains found.")
            return {"CANCELLED"}

        count = _snap_pairs(context, armature, pairs)
        self.report({"INFO"}, f"Snapped {count} IK target(s) to the current pose.")
        return {"FINISHED"}


class SCFILE_OT_reset_ik(bpy.types.Operator):
    """Restore the IK controls and the chain bones to their rest state."""

    bl_idname = "scfile.reset_ik"
    bl_label = "Reset IK Chain"
    bl_options = {"REGISTER", "UNDO"}

    all_chains: bpy.props.BoolProperty(name="All chains", default=False)
    chain_name: bpy.props.StringProperty(name="Chain", default="")

    def execute(self, context: bpy.types.Context):
        armature = _find_armature(context, "")
        pairs = _resolve_pairs(context, armature, self.chain_name, self.all_chains)

        if not pairs:
            chain = next(
                (item for item in _chains(armature) if item.get("name") == self.chain_name),
                None,
            )
            is_fk = armature.get(RIG_MARKER) and (self.all_chains or (chain or {}).get("kind") == "spine")

            if is_fk:
                count = _reset_fk_chain(armature, self.chain_name) if self.chain_name else 0
                _reset_rig_controls(armature)
                context.view_layer.update()
                self.report({"INFO"}, f"Reset {count} FK control(s) to rest.")
                return {"FINISHED"}

            self.report({"WARNING"}, "No IK chains found.")
            return {"CANCELLED"}

        count = _reset_pairs(context, armature, pairs)

        if self.all_chains:
            _reset_pelvis(context, armature)

            if armature.get(RIG_MARKER):
                _reset_rig_controls(armature)
                context.view_layer.update()

        self.report({"INFO"}, f"Reset {count} IK chain(s) to rest.")
        return {"FINISHED"}


class SCFILE_OT_check_rig(bpy.types.Operator):
    """Sweep each chain and report reach, rest bend and flips."""

    bl_idname = "scfile.check_rig"
    bl_label = "Check IK Rig"
    bl_options = {"REGISTER"}

    def execute(self, context: bpy.types.Context):
        armature = _find_armature(context, "")
        chains = _chains(armature)

        if not chains:
            self.report({"WARNING"}, "No IK chains found. Generate a rig first.")
            return {"CANCELLED"}

        lines = [_check_chain(context, armature, chain) for chain in chains]
        report = "\n".join(lines)
        context.scene["scfile_ik_report"] = report

        failures = sum(1 for line in lines if "WARN" in line or "missing" in line)
        if failures:
            self.report({"WARNING"}, f"Rig check: {failures} chain(s) need attention.")
        else:
            self.report({"INFO"}, f"Rig check: all {len(lines)} chain(s) OK.")
        return {"FINISHED"}


class SCFILE_OT_auto_pole(bpy.types.Operator):
    """Solve the pole angle again for one chain."""

    bl_idname = "scfile.auto_pole"
    bl_label = "Auto Pole Angle"
    bl_options = {"REGISTER", "UNDO"}

    chain_name: bpy.props.StringProperty(name="Chain", default="")

    def execute(self, context: bpy.types.Context):
        armature = _find_armature(context, "")
        constraint = _constraint_for(armature, self.chain_name)

        if constraint is None:
            self.report({"WARNING"}, "Chain not found.")
            return {"CANCELLED"}

        chain = next(
            (item for item in _chains(armature) if item.get("name") == self.chain_name),
            None,
        )
        bones = [name for name in (chain or {}).get("bones", []) if name in armature.data.bones]

        if len(bones) < 2:
            bones = [bone.name for bone in _chain_bones_from_constraint(armature, constraint)]

        pole_world = _pole_world(armature, constraint)

        if len(bones) < 2 or _target_world(armature, constraint) is None or pole_world is None:
            self.report({"WARNING"}, "Chain is missing bones, target or pole.")
            return {"CANCELLED"}

        pole_local = armature.matrix_world.inverted() @ pole_world
        angle = _solve_pole_angle(
            context,
            armature,
            constraint,
            bones[0],
            bones[-1],
            pole_local,
        )
        _store_pole_angle(armature, constraint, angle)
        if constraint.target is not None and not constraint.subtarget:
            constraint.target["scfile_ik_pole_angle"] = float(angle)
        constraint.pole_angle = math.radians(float(angle))
        self.report({"INFO"}, f"Pole angle: {angle:.1f}°.")
        return {"FINISHED"}


class SCFILE_OT_hide_helpers(bpy.types.Operator):
    """Show or hide helper and scaler bones that IK drives."""

    bl_idname = "scfile.hide_helpers"
    bl_label = "Hide Helpers"
    bl_options = {"REGISTER", "UNDO"}

    def execute(self, context: bpy.types.Context):
        armature = _find_armature(context, "")
        names = _helper_names(armature, _document(armature))

        if not names:
            self.report({"WARNING"}, "No helper bones found.")
            return {"CANCELLED"}

        hide = any(not armature.data.bones[name].hide for name in names)

        for name in names:
            bone = armature.data.bones[name]
            _remember_bone(bone)
            bone.hide = hide
            bone.hide_select = hide
            pose_bone = armature.pose.bones.get(name)
            if pose_bone is not None:
                if hide:
                    _lock_pose_bone(pose_bone)
                else:
                    _unlock_pose_bone(pose_bone)

        state = "hidden" if hide else "visible"
        self.report({"INFO"}, f"Helper bones are now {state}.")
        return {"FINISHED"}


class SCFILE_OT_toggle_foot_controls(bpy.types.Operator):
    """Enable or disable the foot and toe rotation handles."""

    bl_idname = "scfile.toggle_foot_controls"
    bl_label = "Toggle Foot Controls"
    bl_options = {"REGISTER", "UNDO"}

    def execute(self, context: bpy.types.Context):
        armature = _find_armature(context, "")
        constraints = [
            constraint
            for pose_bone in armature.pose.bones
            for constraint in pose_bone.constraints
            if constraint.name.startswith(FOOT_CONSTRAINT_PREFIX) or constraint.name.startswith(TOE_CONSTRAINT_PREFIX)
        ]

        if not constraints:
            self.report({"WARNING"}, "No foot controls found.")
            return {"CANCELLED"}

        enabling = any(not constraint.enabled for constraint in constraints)

        for constraint in constraints:
            constraint.enabled = enabling

        state = "enabled" if enabling else "disabled"
        self.report({"INFO"}, f"Foot controls {state} for {len(constraints)} bone(s).")
        return {"FINISHED"}


class SCFILE_OT_attach_mask(bpy.types.Operator):
    """Make selected mask armatures follow the active rig bone-for-bone.

    A mask imported as a separate model brings its own armature. This operator
    matches the shared bones by name and constrains the mask to the active rig,
    so IK controls, pelvis and spine drag the mask along without merging the
    two meshes or skeletons.
    """

    bl_idname = "scfile.attach_mask"
    bl_label = "Attach Mask(s)"
    bl_options = {"REGISTER", "UNDO"}

    def execute(self, context: bpy.types.Context):
        try:
            main = _resolve_main(context)

            if context.object is not None and context.object.mode != "OBJECT":
                bpy.ops.object.mode_set(mode="OBJECT")

            masks = [
                obj
                for obj in _mask_candidates(context, main)
                if obj is not main and not obj.get(ATTACH_TARGET_PROPERTY)
            ]

            if not masks:
                self.report({"WARNING"}, "Select the mask armature (or its meshes) together with the main rig.")
                return {"CANCELLED"}

            attached = 0
            constraints = 0

            for mask in masks:
                count = _attach_mask(context, main, mask)

                if count:
                    attached += 1
                    constraints += count

            context.view_layer.update()

            if not attached:
                self.report({"WARNING"}, "The selected armatures share no deform bones with the rig.")
                return {"CANCELLED"}

            self.report({"INFO"}, f"Attached {attached} mask(s) to {main.name} ({constraints} bones).")
        except Exception as error:
            self.report({"ERROR"}, str(error))
            return {"CANCELLED"}

        return {"FINISHED"}


class SCFILE_OT_detach_mask(bpy.types.Operator):
    """Detach mask armatures from the active rig and restore their parents."""

    bl_idname = "scfile.detach_mask"
    bl_label = "Detach Mask(s)"
    bl_options = {"REGISTER", "UNDO"}

    def execute(self, context: bpy.types.Context):
        try:
            armature = _find_armature(context, "")

            if context.object is not None and context.object.mode != "OBJECT":
                bpy.ops.object.mode_set(mode="OBJECT")

            masks = [armature] if _is_mask(armature) else _attached_masks(armature)

            for mask in masks:
                _detach_mask(context, mask)

            context.view_layer.update()

            if not masks:
                self.report({"WARNING"}, "No mask is attached to this rig.")
                return {"CANCELLED"}

            self.report({"INFO"}, f"Detached {len(masks)} mask(s).")
        except Exception as error:
            self.report({"ERROR"}, str(error))
            return {"CANCELLED"}

        return {"FINISHED"}


class SCFILE_OT_color_bones(bpy.types.Operator):
    """Apply the role colours to the rig again."""

    bl_idname = "scfile.color_bones"
    bl_label = "Colour Bones"
    bl_options = {"REGISTER", "UNDO"}

    def execute(self, context: bpy.types.Context):
        armature = _find_armature(context, "")
        document = _document(armature)

        if not document:
            self.report({"WARNING"}, "Import an IK JSON first.")
            return {"CANCELLED"}

        _decorate(context, armature, document, color=True, hide_helpers=False)
        self.report({"INFO"}, "Bone colours updated.")
        return {"FINISHED"}


def _chain_has(
    armature: bpy.types.Object,
    constrained_name: str,
    chain_count: int,
    name: str,
) -> bool:
    """Return True when ``name`` is one of the bones driven by a chain."""

    bone = armature.data.bones.get(constrained_name)

    for _ in range(max(int(chain_count), 1)):
        if bone is None:
            return False
        if bone.name == name:
            return True
        bone = bone.parent

    return False


class SCFILE_OT_select_ik_controls(bpy.types.Operator):
    """Select the IK control empties so they can be grabbed with G.

    The limbs are driven by IK, so the bones themselves cannot be moved by hand.
    This operator jumps from the bone you selected to the control that actually
    moves the limb.
    """

    bl_idname = "scfile.select_ik_controls"
    bl_label = "Select IK Controls"
    bl_options = {"REGISTER", "UNDO"}

    all_controls: bpy.props.BoolProperty(
        name="All controls",
        description="Select every IK target on the scene",
        default=False,
    )
    chain_name: bpy.props.StringProperty(
        name="Chain",
        description="Select the target of this chain",
        default="",
    )

    def execute(self, context: bpy.types.Context):
        empty_controls = [obj for obj in bpy.data.objects if obj.name.startswith(OBJECT_PREFIX) and obj.type == "EMPTY"]

        objects: list[bpy.types.Object] = []
        bones: list[tuple[bpy.types.Object, str]] = []

        def add_constraint(constraint) -> None:
            if constraint is None:
                return

            if getattr(constraint, "subtarget", ""):
                target = constraint.target

                if target is not None and target.type == "ARMATURE":
                    bones.append((target, constraint.subtarget))
            elif constraint.target is not None:
                objects.append(constraint.target)

        if self.chain_name:
            armature = _find_armature(context, "")
            add_constraint(_constraint_for(armature, self.chain_name))

            if not objects and not bones and armature.get(RIG_MARKER):
                prefix = f"{CONTROL_BONE_PREFIX}{self.chain_name}-FK-"
                bones = [
                    (armature, pose_bone.name) for pose_bone in armature.pose.bones if pose_bone.name.startswith(prefix)
                ]

            if not objects and not bones:
                self.report({"WARNING"}, "Chain not found or has no target.")
                return {"CANCELLED"}
        elif self.all_controls:
            armature = _find_armature(context, "")

            if armature.get(RIG_MARKER):
                bones = [
                    (armature, bone.name) for bone in armature.data.bones if bone.name.startswith(CONTROL_BONE_PREFIX)
                ]
            else:
                objects = [obj for obj in empty_controls if obj.name.endswith("_TARGET")] or empty_controls
        else:
            pose_bone = _active_pose_bone(context)

            if pose_bone is None:
                self.report({"WARNING"}, "Select a limb bone first, or use 'All'.")
                return {"CANCELLED"}

            armature = pose_bone.id_data

            for bone in armature.pose.bones:
                for constraint in bone.constraints:
                    if constraint.type != "IK":
                        continue
                    if not constraint.name.startswith(CONSTRAINT_PREFIX):
                        continue
                    if _chain_has(armature, bone.name, constraint.chain_count, pose_bone.name):
                        add_constraint(constraint)

            if not objects and not bones:
                self.report({"WARNING"}, "This bone is not part of an IK chain.")
                return {"CANCELLED"}

        if context.object is not None and context.object.mode != "OBJECT":
            bpy.ops.object.mode_set(mode="OBJECT")

        if bones:
            armature = bones[0][0]
            for obj in list(context.selected_objects):
                obj.select_set(False)
            armature.select_set(True)
            context.view_layer.objects.active = armature
            bpy.ops.object.mode_set(mode="POSE")

            for pose_bone in armature.pose.bones:
                pose_bone.select = False

            for _, name in bones:
                bone = armature.data.bones.get(name)
                pose_bone = armature.pose.bones.get(name)
                if bone is not None and pose_bone is not None:
                    pose_bone.select = True
                    armature.data.bones.active = bone

            self.report({"INFO"}, f"Selected {len(bones)} IK control bone(s).")
            return {"FINISHED"}

        for obj in list(context.selected_objects):
            obj.select_set(False)

        for obj in objects:
            obj.select_set(True)

        context.view_layer.objects.active = objects[0]
        self.report({"INFO"}, f"Selected {len(objects)} IK control(s). Grab with G.")
        return {"FINISHED"}


def _jiggle_document(armature: bpy.types.Object) -> list[dict]:
    raw = armature.get(JIGGLE_CHAINS_PROPERTY)

    if not raw:
        return []

    try:
        chains = json.loads(raw)
    except (TypeError, ValueError):
        return []

    if not isinstance(chains, list):
        return []

    return [chain for chain in chains if isinstance(chain, dict) and chain.get("bones")]


def _clear_jiggle(armature: bpy.types.Object) -> None:
    JIGGLE_STATE.pop(armature.as_pointer(), None)
    armature[JIGGLE_MARKER] = False

    if JIGGLE_CHAINS_PROPERTY in armature:
        del armature[JIGGLE_CHAINS_PROPERTY]


def _jiggle_settings(armature: bpy.types.Object) -> tuple[bool, float, float, float]:
    settings = getattr(armature, "scfile_jiggle", None)

    if settings is None:
        return True, JIGGLE_DEFAULT_STIFFNESS, JIGGLE_DEFAULT_DAMPING, JIGGLE_DEFAULT_GRAVITY

    return settings.enabled, settings.stiffness, settings.damping, settings.gravity


def _apply_jiggle(
    context: bpy.types.Context,
    armature: bpy.types.Object,
    document: dict,
) -> int:
    """Register the detected jiggle chains and enable the simulation."""

    entries = document.get("jiggle") or []
    chains: list[dict] = []
    names: list[str] = []

    for entry in entries:
        bones = [name for name in entry.get("bones", []) if name in armature.data.bones]

        if not bones:
            continue

        chains.append(
            {
                "name": entry.get("name") or bones[0],
                "anchor": entry.get("anchor"),
                "bones": bones,
            }
        )
        names.extend(bones)

    if not chains:
        _clear_jiggle(armature)
        return 0

    armature[JIGGLE_CHAINS_PROPERTY] = json.dumps(chains)
    armature[JIGGLE_MARKER] = True
    JIGGLE_STATE.pop(armature.as_pointer(), None)

    collection = _bone_collection(armature, JIGGLE_COLLECTION)

    for name in names:
        bone = armature.data.bones.get(name)

        if bone is not None:
            _assign_bone(collection, bone)
            _set_bone_color(bone, JIGGLE_COLOR)

        pose_bone = armature.pose.bones.get(name)

        if pose_bone is not None:
            pose_bone.rotation_mode = "QUATERNION"

    return len(chains)


def _step_jiggle(
    armature: bpy.types.Object,
    chains: list[dict],
    frame: int,
    dt: float,
    stiffness: float,
    damping: float,
    gravity: float,
    *,
    live: bool = False,
) -> None:
    """Advance one damped-spring step for every jiggle bone on the armature."""

    key = armature.as_pointer()
    state = JIGGLE_STATE.get(key)

    if live:
        # While the timeline is paused the timer continues from the current
        # spring state, so dragging a bone in the viewport produces the same
        # lag as playing the animation.
        fresh = state is None or state.get("bones") is None
    else:
        fresh = state is None or state.get("frame") is None or frame - state["frame"] != 1

    if fresh:
        state = {"frame": frame, "bones": {}}
        JIGGLE_STATE[key] = state
    elif not live:
        state["frame"] = frame

    gravity_vector = armature.matrix_world.to_3x3().inverted() @ Vector((0.0, 0.0, -9.81))
    gravity_vector *= gravity

    for chain in chains:
        anchor_name = chain.get("anchor")
        anchor = armature.pose.bones.get(anchor_name) if anchor_name else None
        parent_pose = anchor.matrix.copy() if anchor is not None else Matrix.Identity(4)
        parent_data = armature.data.bones.get(anchor_name) if anchor_name else None

        for name in chain.get("bones", []):
            data = armature.data.bones.get(name)
            pose_bone = armature.pose.bones.get(name)

            if data is None or pose_bone is None:
                continue

            if parent_data is None:
                rest = data.matrix_local.copy()
            else:
                rest = parent_data.matrix_local.inverted() @ data.matrix_local

            target = parent_pose @ rest
            head = target.translation.copy()
            length = max(data.length, 1e-5)
            target_tip = target @ Vector((0.0, length, 0.0))

            bone_state = state["bones"].get(name)
            initialize = fresh or bone_state is None

            if bone_state is None:
                bone_state = {"p": target_tip.copy(), "v": Vector((0.0, 0.0, 0.0))}
                state["bones"][name] = bone_state

            position = bone_state["p"]
            velocity = bone_state["v"]

            if initialize:
                position = target_tip.copy()
                velocity = Vector((0.0, 0.0, 0.0))
            else:
                acceleration = (target_tip - position) * stiffness - velocity * damping + gravity_vector
                velocity = velocity + acceleration * dt
                position = position + velocity * dt

            desired = position - head

            if desired.length < 1e-6:
                desired = target_tip - head

            if desired.length < 1e-6:
                desired = Vector((0.0, length, 0.0))

            aim = head + desired.normalized() * length
            base = target_tip - head

            if base.length < 1e-6:
                base = Vector((0.0, length, 0.0))

            align = base.normalized().rotation_difference((aim - head).normalized())
            rotation = align @ target.to_quaternion()
            simulated = rotation.to_matrix().to_4x4()
            simulated.translation = head

            basis = rest.inverted() @ parent_pose.inverted() @ simulated
            quaternion = basis.to_quaternion()
            quaternion.normalize()

            pose_bone.rotation_mode = "QUATERNION"
            pose_bone.rotation_quaternion = quaternion
            pose_bone.location = (0.0, 0.0, 0.0)
            pose_bone.scale = (1.0, 1.0, 1.0)

            bone_state["p"] = position
            bone_state["v"] = velocity
            parent_pose = simulated
            parent_data = data


def _jiggle_frame_change(scene: bpy.types.Scene, depsgraph: bpy.types.Depsgraph | None = None) -> None:
    """Frame handler that advances the secondary-motion simulation."""

    if scene is None:
        return

    frame = scene.frame_current
    fps = scene.render.fps / max(scene.render.fps_base, 1e-6)
    dt = 1.0 / max(fps, 1.0)

    for armature in scene.objects:
        if armature.type != "ARMATURE" or not armature.get(JIGGLE_MARKER):
            continue

        enabled, stiffness, damping, gravity = _jiggle_settings(armature)

        if not enabled:
            continue

        chains = _jiggle_document(armature)

        if chains:
            _step_jiggle(armature, chains, frame, dt, stiffness, damping, gravity)


_KEYBOARD_TRANSFORMS = {
    "TRANSFORM_OT_translate",
    "TRANSFORM_OT_rotate",
    "TRANSFORM_OT_resize",
    "TRANSFORM_OT_transform",
    "TRANSFORM_OT_trackball",
    "TRANSFORM_OT_shear",
    "TRANSFORM_OT_shrink_fatten",
    "TRANSFORM_OT_push_pull",
    "TRANSFORM_OT_tilt",
    "TRANSFORM_OT_tosphere",
    "TRANSFORM_OT_bend",
    "TRANSFORM_OT_vertex_warp",
}


def _jiggle_modal_active(context: bpy.types.Context) -> bool:
    """Return True when the live simulation must pause for a modal operator.

    The transform gizmo and other modal tools stop following the mouse if the
    timer writes pose data while they own the input. Keyboard transforms
    (``G``/``R``/``S``) use the same operators but with ``release_confirm``
    unset, and they tolerate the simulation, so live jiggle keeps working
    there. Only the gizmo path is paused.
    """

    for window in context.window_manager.windows:
        for operator in getattr(window, "modal_operators", ()) or ():
            name = operator.bl_idname

            if name == "TRANSFORM_OT_from_gizmo":
                return True

            if name in _KEYBOARD_TRANSFORMS:
                try:
                    release_confirm = bool(operator.properties.release_confirm)
                except (AttributeError, TypeError):
                    release_confirm = True

                if not release_confirm:
                    continue

            return True

    return False


def _jiggle_timer() -> float:
    """Keep the springs alive while the timeline is paused.

    The frame handler only runs when the frame changes. Without this timer,
    moving the pelvis or another parent in the viewport leaves the jiggle bones
    rigidly attached and they never trail behind.
    """

    global _JIGGLE_TIMER_LAST

    context = bpy.context
    screen = getattr(context, "screen", None)

    if screen is None or getattr(screen, "is_animation_playing", False):
        _JIGGLE_TIMER_LAST = None
        return JIGGLE_TIMER_INTERVAL

    scene = context.scene

    if scene is None:
        _JIGGLE_TIMER_LAST = None
        return JIGGLE_TIMER_INTERVAL

    # Never touch pose data while the transform gizmo (or another modal tool)
    # is running: doing so fights the operator and can make gizmo drags stop
    # following the mouse. Keyboard G/R/S is allowed below, so the live jiggle
    # still reacts while the bone is being moved. The spring keeps its previous
    # state and catches up as soon as a gizmo drag finishes.
    if _jiggle_modal_active(context):
        _JIGGLE_TIMER_LAST = None
        return JIGGLE_TIMER_INTERVAL

    now = time.perf_counter()
    last = _JIGGLE_TIMER_LAST
    _JIGGLE_TIMER_LAST = now
    elapsed = JIGGLE_TIMER_INTERVAL if last is None else min(max(now - last, 0.0), 1.0 / 10.0)
    steps = max(1, min(4, int(elapsed / JIGGLE_TIMER_INTERVAL + 0.5)))
    dt = elapsed / steps
    frame = scene.frame_current
    stepped = False

    for armature in scene.objects:
        if armature.type != "ARMATURE" or not armature.get(JIGGLE_MARKER):
            continue

        enabled, stiffness, damping, gravity = _jiggle_settings(armature)
        settings = getattr(armature, "scfile_jiggle", None)

        if not enabled or (settings is not None and not settings.live_update):
            continue

        state = JIGGLE_STATE.get(armature.as_pointer())

        if state is not None and state.get("frame") != frame:
            # The frame handler owns this step; wait for it to catch up.
            continue

        chains = _jiggle_document(armature)

        if chains:
            for _ in range(steps):
                _step_jiggle(armature, chains, frame, dt, stiffness, damping, gravity, live=True)

            stepped = True

    if stepped:
        for window in context.window_manager.windows:
            for area in window.screen.areas:
                area.tag_redraw()

    return JIGGLE_TIMER_INTERVAL


class SCFILE_OT_reset_jiggle(bpy.types.Operator):
    """Reset the jiggle simulation to the current pose."""

    bl_idname = "scfile.reset_jiggle"
    bl_label = "Reset Jiggle"
    bl_options = {"REGISTER", "UNDO"}

    def execute(self, context: bpy.types.Context):
        armature = _find_armature(context, "")
        JIGGLE_STATE.pop(armature.as_pointer(), None)

        for chain in _jiggle_document(armature):
            for name in chain.get("bones", []):
                pose_bone = armature.pose.bones.get(name)

                if pose_bone is not None:
                    pose_bone.rotation_mode = "QUATERNION"
                    pose_bone.rotation_quaternion = (1.0, 0.0, 0.0, 0.0)

        context.view_layer.update()
        return {"FINISHED"}


class SCFILE_PT_ik_panel(bpy.types.Panel):
    bl_label = "SCFile IK"
    bl_space_type = "VIEW_3D"
    bl_region_type = "UI"
    bl_category = "SCFile"

    def draw(self, context: bpy.types.Context):
        layout = self.layout

        column = layout.column(align=True)
        column.operator(SCFILE_OT_generate_rig.bl_idname, text="Generate Full Rig", icon="ARMATURE_DATA")
        column.operator(SCFILE_OT_quick_ik.bl_idname, text="Quick IK (empties)", icon="EMPTY_DATA")

        try:
            armature = _find_armature(context, "")
        except ValueError:
            layout.label(text="Select an imported armature first.", icon="ERROR")
            return

        if armature.get(RIG_MARKER):
            box = layout.box()
            box.label(text="Full rig", icon="ARMATURE_DATA")
            row = box.row(align=True)
            row.operator(SCFILE_OT_rebuild_rig.bl_idname, text="Rebuild")
            row.operator(SCFILE_OT_toggle_deform.bl_idname, text="Deform bones")

        box = layout.box()
        box.label(text="Mask / extra models", icon="MOD_ARMATURE")
        masks = _attached_masks(armature)
        if _is_mask(armature):
            target = armature.get(ATTACH_TARGET_PROPERTY)
            box.label(text=f"Attached to: {target}", icon="LINKED")
            box.operator(SCFILE_OT_detach_mask.bl_idname, text="Detach Mask")
        else:
            row = box.row(align=True)
            row.operator(SCFILE_OT_attach_mask.bl_idname, text="Attach Mask(s)", icon="LINKED")
            row.operator(SCFILE_OT_detach_mask.bl_idname, text="Detach", icon="UNLINKED")
            if masks:
                box.label(text=f"{len(masks)} attached mask(s)", icon="INFO")
            else:
                box.label(text="Select the mask armature with the rig.", icon="BLANK1")

        jiggle = _jiggle_document(armature)
        settings = getattr(armature, "scfile_jiggle", None)

        if jiggle and settings is not None:
            box = layout.box()
            box.label(text="Jiggle physics", icon="PHYSICS")
            box.prop(settings, "enabled", text="Enabled")
            box.prop(settings, "live_update", text="Live update while paused")

            column = box.column(align=True)
            column.active = settings.enabled
            column.prop(settings, "stiffness")
            column.prop(settings, "damping")
            column.prop(settings, "gravity")

            row = box.row(align=True)
            row.label(text=f"{len(jiggle)} chain(s)", icon="BONE_DATA")
            row.operator(SCFILE_OT_reset_jiggle.bl_idname, text="Reset")

        chains = _chains(armature)

        if not chains:
            layout.label(text="No IK chains on this armature.", icon="INFO")
            layout.label(text="Generate a rig from the skeleton.", icon="BLANK1")
            return

        row = layout.row(align=True)
        row.operator(SCFILE_OT_toggle_ik.bl_idname, text="IK On/Off")
        row.operator(SCFILE_OT_toggle_ik.bl_idname, text="All").all_chains = True

        row = layout.row(align=True)
        row.operator(SCFILE_OT_select_ik_controls.bl_idname, text="Select target")
        row.operator(SCFILE_OT_select_ik_controls.bl_idname, text="All").all_controls = True

        row = layout.row(align=True)
        row.operator(SCFILE_OT_snap_ik_targets.bl_idname, text="Snap to pose").all_chains = True
        row.operator(SCFILE_OT_reset_ik.bl_idname, text="Reset pose").all_chains = True

        row = layout.row(align=True)
        row.operator(SCFILE_OT_check_rig.bl_idname, text="Check rig")
        row.operator(SCFILE_OT_hide_helpers.bl_idname, text="Hide helpers")

        row = layout.row(align=True)
        row.operator(SCFILE_OT_toggle_foot_controls.bl_idname, text="Foot/Toe")
        row.operator(SCFILE_OT_color_bones.bl_idname, text="Colours")

        box = layout.box()
        box.label(text="Chains", icon="ARMATURE_DATA")

        for chain in chains:
            name = chain.get("name") or "?"
            constraint = _constraint_for(armature, name)
            enabled = constraint is not None and _constraint_enabled(armature, constraint)
            is_fk = constraint is None and armature.get(RIG_MARKER) and chain.get("kind") == "spine"

            row = box.row(align=True)

            if is_fk:
                row.label(text=f"{name} (FK)", icon="BONE_DATA")
            else:
                toggle = row.operator(
                    SCFILE_OT_toggle_ik.bl_idname,
                    text="",
                    icon="CHECKBOX_HLT" if enabled else "CHECKBOX_DEHLT",
                )
                toggle.chain_name = name
                row.label(text=name)

            select = row.operator(
                SCFILE_OT_select_ik_controls.bl_idname,
                text="",
                icon="RESTRICT_SELECT_OFF",
            )
            select.chain_name = name

            reset = row.operator(SCFILE_OT_reset_ik.bl_idname, text="", icon="LOOP_BACK")
            reset.chain_name = name

            if constraint is not None:
                sub = box.row(align=True)
                sub.label(text="Pole")
                sub.prop(constraint, "pole_angle", text="")
                sub.prop(constraint, "use_stretch", text="Stretch")
                auto = sub.operator(SCFILE_OT_auto_pole.bl_idname, text="Auto")
                auto.chain_name = name

                prop = _fk_property(armature, constraint)

                if prop is not None:
                    box.row(align=True).prop(armature, f'["{prop}"]', text="IK influence", slider=True)

        report = context.scene.get("scfile_ik_report")

        if report:
            box = layout.box()
            box.label(text="Rig check", icon="INFO")
            for line in report.splitlines():
                box.label(text=line)

        box = layout.box()
        box.label(text="Controls", icon="EMPTY_DATA")
        box.label(text="SPHERE = hand/foot target (move it).")
        box.label(text="ARROW = pole on the joint (twist the bend).")
        box.label(text="CIRCLE = foot / toe rotation.")
        box.label(text="CUBE = pelvis / hips (move it).")
        box.label(text="Bones inside the chain are outputs, not controls.")


classes = (
    SCFILE_PG_jiggle,
    SCFILE_OT_generate_rig,
    SCFILE_OT_rebuild_rig,
    SCFILE_OT_toggle_deform,
    SCFILE_OT_quick_ik,
    SCFILE_OT_toggle_ik,
    SCFILE_OT_snap_ik_targets,
    SCFILE_OT_reset_ik,
    SCFILE_OT_check_rig,
    SCFILE_OT_auto_pole,
    SCFILE_OT_hide_helpers,
    SCFILE_OT_toggle_foot_controls,
    SCFILE_OT_attach_mask,
    SCFILE_OT_detach_mask,
    SCFILE_OT_color_bones,
    SCFILE_OT_select_ik_controls,
    SCFILE_OT_reset_jiggle,
    SCFILE_PT_ik_panel,
)


def register():
    for cls in classes:
        bpy.utils.register_class(cls)

    bpy.types.Object.scfile_jiggle = bpy.props.PointerProperty(type=SCFILE_PG_jiggle)

    if _jiggle_frame_change not in bpy.app.handlers.frame_change_post:
        bpy.app.handlers.frame_change_post.append(_jiggle_frame_change)

    if not bpy.app.timers.is_registered(_jiggle_timer):
        bpy.app.timers.register(_jiggle_timer, persistent=True)


def unregister():
    if _jiggle_frame_change in bpy.app.handlers.frame_change_post:
        bpy.app.handlers.frame_change_post.remove(_jiggle_frame_change)

    if bpy.app.timers.is_registered(_jiggle_timer):
        bpy.app.timers.unregister(_jiggle_timer)

    if hasattr(bpy.types.Object, "scfile_jiggle"):
        del bpy.types.Object.scfile_jiggle

    JIGGLE_STATE.clear()

    for cls in reversed(classes):
        bpy.utils.unregister_class(cls)


if __name__ == "__main__":
    register()
