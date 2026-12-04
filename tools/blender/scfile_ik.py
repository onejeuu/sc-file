"""
Import ``*.ik.json`` sidecars produced by ``scfile`` and build IK constraints.

Install as a Blender add-on:
    1. Save this file anywhere.
    2. Edit > Preferences > Add-ons > Install from Disk.
    3. Select ``scfile_ik.py`` and enable "SCFile IK Rig".

The sidecar is written next to a converted model when ``scfile convert`` is
called with ``--ik-json`` (or the "IK JSON" option in the desktop app).
"""

from __future__ import annotations

import json
import math
from pathlib import Path

import bpy
from mathutils import Matrix, Vector


bl_info = {
    "name": "SCFile IK Rig",
    "author": "sc-file",
    "version": (0, 2, 0),
    "blender": (4, 0, 0),
    "location": "View3D > Sidebar > SCFile, File > Import",
    "description": "Apply IK chains exported from STALCRAFT models by scfile",
    "category": "Rigging",
}

SCHEMA = "scfile.ik/1"
CONSTRAINT_PREFIX = "scfile_ik_"
OBJECT_PREFIX = "SCFILE_IK_"
CONTROL_COLLECTION = "SCFile IK Controls"

DRIVEN_COLLECTION = "SCFile IK Driven"
TARGET_COLLECTION = "SCFile IK Targets"
HELPER_COLLECTION = "SCFile Helpers"
BONE_COLLECTIONS = (DRIVEN_COLLECTION, TARGET_COLLECTION, HELPER_COLLECTION)

FOOT_CONSTRAINT_PREFIX = f"{CONSTRAINT_PREFIX}foot_"
TOE_CONSTRAINT_PREFIX = f"{CONSTRAINT_PREFIX}toe_"

COLOR_DRIVEN = (1.0, 0.22, 0.22)
COLOR_TARGET = (1.0, 0.75, 0.15)
COLOR_HELPER = (0.35, 0.35, 0.35)


def _load(path: str) -> dict:
    with Path(path).open("r", encoding="utf-8") as file:
        document = json.load(file)

    if document.get("schema") != SCHEMA:
        raise ValueError(f"Unsupported IK document schema: {document.get('schema')!r}")

    return document


def _find_armature(context: bpy.types.Context, name: str) -> bpy.types.Object:
    obj = bpy.data.objects.get(name)
    if obj is not None and obj.type == "ARMATURE":
        return obj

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

    armatures = [item for item in context.scene.objects if item.type == "ARMATURE"]
    if len(armatures) == 1:
        return armatures[0]

    raise ValueError("Select an armature object or pass its exact name in the IK document.")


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


def _clear(armature: bpy.types.Object) -> None:
    for pose_bone in armature.pose.bones:
        for constraint in list(pose_bone.constraints):
            if constraint.name.startswith(CONSTRAINT_PREFIX):
                pose_bone.constraints.remove(constraint)

    doomed = [
        obj
        for obj in bpy.data.objects
        if obj.name.startswith(OBJECT_PREFIX) and _belongs_to(obj, armature)
    ]

    for obj in doomed:
        bpy.data.objects.remove(obj, do_unlink=True)

    _unlock_pose_bones(armature)
    _restore_bones(armature)

    for name in BONE_COLLECTIONS:
        collection = armature.data.collections.get(name)
        if collection is not None:
            armature.data.collections.remove(collection)

    collection = bpy.data.collections.get(CONTROL_COLLECTION)
    if collection is not None and not collection.objects:
        bpy.data.collections.remove(collection)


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


def _solve_pole_angle(
    context: bpy.types.Context,
    armature: bpy.types.Object,
    constraint: bpy.types.IKConstraint,
    target: bpy.types.Object,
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
    original_world = target.matrix_world.copy()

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
    target.matrix_world = pulled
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

    target.matrix_world = original_world
    constraint.pole_angle = math.radians(best_angle)
    context.view_layer.update()

    return best_angle


def _fix_lengths(
    context: bpy.types.Context,
    armature: bpy.types.Object,
    chains: list[dict],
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
        for chain in chains:
            names = [name for name in chain.get("bones", []) if name in edit_bones]
            if len(names) < 2:
                continue

            target_name = (chain.get("target") or {}).get("bone")
            segments = list(zip(names, names[1:]))

            if target_name and target_name in edit_bones:
                segments.append((names[-1], target_name))

            # Disconnect first so changing a tail cannot move a child head.
            for name, _ in segments:
                edit_bones[name].use_connect = False

            for name, next_name in segments:
                bone = edit_bones[name]
                joint = edit_bones[next_name].head
                if (joint - bone.head).length > 1e-5:
                    bone.tail = joint.copy()

            _bend_rest_pose(edit_bones, names, target_name, chain.get("pole") or {})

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

    tip = (
        edit_bones[target_name].head
        if target_name and target_name in edit_bones
        else lower.tail
    )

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
    return [(pose_bone, constraint) for pose_bone, constraint in _constraint_pairs(armature) if constraint.name == wanted]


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

    pose_bone = context.active_pose_bone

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
    moves: list[tuple[bpy.types.Object, Vector]] = []

    for pose_bone, constraint in pairs:
        if constraint.target is None:
            continue
        tip = evaluated.pose.bones[pose_bone.name].tail.copy()
        moves.append((constraint.target, armature.matrix_world @ tip))

    for target, world in moves:
        matrix = target.matrix_world.copy()
        matrix.translation = world
        target.matrix_world = matrix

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
            obj = bpy.data.objects.get(f"{OBJECT_PREFIX}{label}_{suffix}")
            if obj is not None:
                _restore_rest(obj)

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

        angle = constraint.target.get("scfile_ik_pole_angle") if constraint.target is not None else None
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
    target = constraint.target
    pole = constraint.pole_target

    if target is None or pole is None:
        return 0, 0.0

    saved = target.matrix_world.copy()
    enabled = constraint.enabled

    root = armature.matrix_world @ armature.data.bones[upper].head_local
    tip = armature.matrix_world @ armature.data.bones[lower].tail_local
    axis = (tip - root).normalized()
    perp = pole.matrix_world.translation - root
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

        matrix = target.matrix_world.copy()
        matrix.translation = world
        target.matrix_world = matrix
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

    target.matrix_world = saved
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
        return f"{name}: no IK constraint"

    upper, lower = bones[0], bones[-1]
    length = sum(armature.data.bones[bone].length for bone in bones)
    root = armature.matrix_world @ armature.data.bones[upper].head_local
    target = constraint.target

    if target is None:
        return f"{name}: no target"

    problems: list[str] = []
    reach = (target.matrix_world.translation - root).length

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


def _apply_chain(
    context: bpy.types.Context,
    armature: bpy.types.Object,
    chain: dict,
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

    if pole_name and pole_name in armature.data.bones:
        pole_bone = armature.data.bones[pole_name]

        # The visible control sits exactly on the helper bone, which is where
        # users expect it. The helper itself is almost on the limb axis, so a
        # hidden aim is pushed sideways and the constraint follows it.
        control_local = pole_bone.head_local.copy()
        aim_local = _pole_position(armature, bones, pole_bone)

        pole = _empty(
            context,
            armature,
            collection,
            f"{OBJECT_PREFIX}{label}_POLE",
            control_local,
            max(pole_bone.length * 0.3, 0.025),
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
            max(pole_bone.length * 0.1, 0.01),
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
                target,
                bones[0],
                bones[-1],
                aim_local,
            )
        elif angle is None:
            angle = 0.0

        constraint.pole_angle = math.radians(float(angle))
        target["scfile_ik_pole_angle"] = float(angle)
    else:
        constraint.pole_angle = 0.0

    _apply_foot(context, armature, chain, collection, label)
    context.view_layer.update()


class SCFILE_OT_import_ik_json(bpy.types.Operator):
    """Import an IK JSON sidecar and create IK constraints"""

    bl_idname = "scfile.import_ik_json"
    bl_label = "Import SCFile IK JSON"
    bl_options = {"REGISTER", "UNDO"}

    filepath: bpy.props.StringProperty(subtype="FILE_PATH")
    filter_glob: bpy.props.StringProperty(default="*.json", options={"HIDDEN"})

    auto_pole_angle: bpy.props.BoolProperty(
        name="Auto pole angle",
        description="Solve the pole angle that bends the chain towards the pole helper",
        default=True,
    )
    fix_lengths: bpy.props.BoolProperty(
        name="Fix bone lengths",
        description="Align chain bones with the real joints from the IK document",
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

    def invoke(self, context: bpy.types.Context, event: bpy.types.Event):
        context.window_manager.fileselect_add(self)
        return {"RUNNING_MODAL"}

    def execute(self, context: bpy.types.Context):
        try:
            document = _load(self.filepath)
            armature = _find_armature(context, document.get("armature") or "")

            if context.object is not None and context.object.mode != "OBJECT":
                bpy.ops.object.mode_set(mode="OBJECT")

            if self.clear_existing:
                _clear(armature)

            context.scene["scfile_ik_report"] = ""
            armature["scfile_ik_document"] = json.dumps(document, ensure_ascii=False)

            chains = document.get("chains", [])

            if self.fix_lengths and chains:
                _fix_lengths(context, armature, chains)

            created = 0

            for chain in chains:
                try:
                    _apply_chain(
                        context,
                        armature,
                        chain,
                        auto_pole_angle=self.auto_pole_angle,
                    )
                    created += 1
                except ValueError as error:
                    self.report({"WARNING"}, str(error))

            if chains:
                _decorate(
                    context,
                    armature,
                    document,
                    color=self.color_bones,
                    hide_helpers=self.hide_helpers,
                )

            context.view_layer.update()
            self.report({"INFO"}, f"Created {created} IK chain(s) on {armature.name}.")

        except Exception as error:
            self.report({"ERROR"}, str(error))
            return {"CANCELLED"}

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

        enabling = any(not constraint.enabled for _, constraint in pairs)

        if enabling:
            # Snap only the chains that are about to be enabled. Already
            # enabled chains already have their target on the limb tip.
            _snap_pairs(
                context,
                armature,
                [(pose_bone, constraint) for pose_bone, constraint in pairs if not constraint.enabled],
            )

        for _, constraint in pairs:
            constraint.enabled = enabling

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
            self.report({"WARNING"}, "No IK chains found.")
            return {"CANCELLED"}

        count = _reset_pairs(context, armature, pairs)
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
            self.report({"WARNING"}, "No IK chains found. Import an IK JSON first.")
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

        if len(bones) < 2 or constraint.target is None or constraint.pole_target is None:
            self.report({"WARNING"}, "Chain is missing bones, target or pole.")
            return {"CANCELLED"}

        pole_local = armature.matrix_world.inverted() @ constraint.pole_target.matrix_world.translation
        angle = _solve_pole_angle(
            context,
            armature,
            constraint,
            constraint.target,
            bones[0],
            bones[-1],
            pole_local,
        )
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
            if constraint.name.startswith(FOOT_CONSTRAINT_PREFIX)
            or constraint.name.startswith(TOE_CONSTRAINT_PREFIX)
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
        controls = [
            obj
            for obj in bpy.data.objects
            if obj.name.startswith(OBJECT_PREFIX) and obj.type == "EMPTY"
        ]

        if not controls:
            self.report({"WARNING"}, "No IK controls found. Import an IK JSON first.")
            return {"CANCELLED"}

        if self.chain_name:
            armature = _find_armature(context, "")
            constraint = _constraint_for(armature, self.chain_name)
            chosen = [constraint.target] if constraint is not None and constraint.target is not None else []

            if not chosen:
                self.report({"WARNING"}, "Chain not found or has no target.")
                return {"CANCELLED"}
        elif self.all_controls:
            chosen = [obj for obj in controls if obj.name.endswith("_TARGET")] or controls
        else:
            pose_bone = context.active_pose_bone

            if pose_bone is None:
                self.report({"WARNING"}, "Select a limb bone first, or use 'All'.")
                return {"CANCELLED"}

            armature = pose_bone.id_data
            chosen = []

            for bone in armature.pose.bones:
                for constraint in bone.constraints:
                    if constraint.type != "IK":
                        continue
                    if not constraint.name.startswith(CONSTRAINT_PREFIX):
                        continue
                    if constraint.target is None:
                        continue
                    if _chain_has(armature, bone.name, constraint.chain_count, pose_bone.name):
                        chosen.append(constraint.target)

            if not chosen:
                self.report({"WARNING"}, "This bone is not part of an IK chain.")
                return {"CANCELLED"}

        if context.object is not None and context.object.mode != "OBJECT":
            bpy.ops.object.mode_set(mode="OBJECT")

        for obj in list(context.selected_objects):
            obj.select_set(False)

        for obj in chosen:
            obj.select_set(True)

        context.view_layer.objects.active = chosen[0]
        self.report({"INFO"}, f"Selected {len(chosen)} IK control(s). Grab with G.")
        return {"FINISHED"}


class SCFILE_PT_ik_panel(bpy.types.Panel):
    bl_label = "SCFile IK"
    bl_space_type = "VIEW_3D"
    bl_region_type = "UI"
    bl_category = "SCFile"

    def draw(self, context: bpy.types.Context):
        layout = self.layout
        layout.operator(SCFILE_OT_import_ik_json.bl_idname, text="Import IK JSON")

        try:
            armature = _find_armature(context, "")
        except ValueError:
            layout.label(text="Select an armature first.", icon="ERROR")
            layout.label(text="Export with: scfile convert --ik-json", icon="BLANK1")
            return

        chains = _chains(armature)

        if not chains:
            layout.label(text="No IK chains on this armature.", icon="INFO")
            layout.label(text="Import a matching .ik.json sidecar.", icon="BLANK1")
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
            enabled = constraint is not None and constraint.enabled

            row = box.row(align=True)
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
        box.label(text="Bones inside the chain are outputs, not controls.")

        layout.label(text="Export with: scfile convert --ik-json", icon="BLANK1")


def _menu_import(self, context: bpy.types.Context):
    self.layout.operator(SCFILE_OT_import_ik_json.bl_idname, text="SCFile IK Rig (.json)")


classes = (
    SCFILE_OT_import_ik_json,
    SCFILE_OT_toggle_ik,
    SCFILE_OT_snap_ik_targets,
    SCFILE_OT_reset_ik,
    SCFILE_OT_check_rig,
    SCFILE_OT_auto_pole,
    SCFILE_OT_hide_helpers,
    SCFILE_OT_toggle_foot_controls,
    SCFILE_OT_color_bones,
    SCFILE_OT_select_ik_controls,
    SCFILE_PT_ik_panel,
)


def register():
    for cls in classes:
        bpy.utils.register_class(cls)

    bpy.types.TOPBAR_MT_file_import.append(_menu_import)


def unregister():
    bpy.types.TOPBAR_MT_file_import.remove(_menu_import)

    for cls in reversed(classes):
        bpy.utils.unregister_class(cls)


if __name__ == "__main__":
    register()
