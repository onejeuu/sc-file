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
    "version": (0, 1, 0),
    "blender": (4, 0, 0),
    "location": "View3D > Sidebar > SCFile, File > Import",
    "description": "Apply IK chains exported from STALCRAFT models by scfile",
    "category": "Rigging",
}

SCHEMA = "scfile.ik/1"
CONSTRAINT_PREFIX = "scfile_ik_"
OBJECT_PREFIX = "SCFILE_IK_"
CONTROL_COLLECTION = "SCFile IK Controls"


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

    armatures = [item for item in context.scene.objects if item.type == "ARMATURE"]
    if len(armatures) == 1:
        return armatures[0]

    raise ValueError("Select an armature object or pass its exact name in the IK document.")


def _clear(armature: bpy.types.Object) -> None:
    for pose_bone in armature.pose.bones:
        for constraint in list(pose_bone.constraints):
            if constraint.name.startswith(CONSTRAINT_PREFIX):
                pose_bone.constraints.remove(constraint)

    for obj in list(bpy.data.objects):
        if obj.name.startswith(OBJECT_PREFIX):
            bpy.data.objects.remove(obj, do_unlink=True)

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
    obj.parent = armature
    obj.matrix_parent_inverse = Matrix.Identity(4)
    obj.location = location

    return obj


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

    constraint = pose_bone.constraints.new("IK")
    constraint.name = f"{CONSTRAINT_PREFIX}{label}"
    constraint.target = target
    constraint.chain_count = int(chain.get("chain_count", len(bones)))
    constraint.use_stretch = bool(chain.get("use_stretch", False))

    pole_data = chain.get("pole") or {}
    pole_name = pole_data.get("bone")

    if not pole_name or pole_name not in armature.data.bones:
        return

    pole_bone = armature.data.bones[pole_name]

    # The visible cube sits exactly on the helper bone, which is where users
    # expect the pole control to be. The helper itself is almost on the limb
    # axis, so a hidden aim is pushed sideways and the constraint follows it.
    cube_local = pole_bone.head_local.copy()
    aim_local = _pole_position(armature, bones, pole_bone)

    pole = _empty(
        context,
        armature,
        collection,
        f"{OBJECT_PREFIX}{label}_POLE",
        cube_local,
        max(pole_bone.length * 0.25, 0.02),
        display="CUBE",
    )

    if anchor_name:
        _bone_parent(context, armature, pole, anchor_name)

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
    # with the cube, but keep it evaluated: the IK constraint needs it.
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
            bones[1],
            aim_local,
        )
    elif angle is None:
        angle = 0.0

    constraint.pole_angle = math.radians(float(angle))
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

            context.view_layer.update()
            self.report({"INFO"}, f"Created {created} IK chain(s) on {armature.name}.")

        except Exception as error:
            self.report({"ERROR"}, str(error))
            return {"CANCELLED"}

        return {"FINISHED"}


class SCFILE_OT_toggle_ik(bpy.types.Operator):
    """Toggle IK for the selected chain, or for every chain on the armature.

    IK drives the chain bones, so rotating them by hand has no effect while it
    is active. Disable it to pose the limb in FK, then enable it again to keep
    the current pose as the new IK goal.
    """

    bl_idname = "scfile.toggle_ik"
    bl_label = "Toggle IK"
    bl_options = {"REGISTER", "UNDO"}

    all_chains: bpy.props.BoolProperty(
        name="All chains",
        description="Toggle every IK chain on the armature",
        default=False,
    )

    def execute(self, context: bpy.types.Context):
        armature = _find_armature(context, "")
        pose_bone = context.active_pose_bone

        constraints = []

        if self.all_chains or pose_bone is None:
            constraints = [
                constraint
                for bone in armature.pose.bones
                for constraint in bone.constraints
                if constraint.type == "IK" and constraint.name.startswith(CONSTRAINT_PREFIX)
            ]
        else:
            constraints = [
                constraint
                for constraint in pose_bone.constraints
                if constraint.type == "IK" and constraint.name.startswith(CONSTRAINT_PREFIX)
            ]

        if not constraints:
            self.report({"WARNING"}, "Select a chain bone (forearm or calf) first.")
            return {"CANCELLED"}

        enabling = any(not constraint.enabled for constraint in constraints)

        for constraint in constraints:
            constraint.enabled = enabling

        state = "enabled" if enabling else "disabled"
        self.report({"INFO"}, f"IK {state} for {len(constraints)} chain(s).")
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

    def execute(self, context: bpy.types.Context):
        controls = [
            obj
            for obj in bpy.data.objects
            if obj.name.startswith(OBJECT_PREFIX) and obj.type == "EMPTY"
        ]

        if not controls:
            self.report({"WARNING"}, "No IK controls found. Import an IK JSON first.")
            return {"CANCELLED"}

        if self.all_controls:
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

        pose_bone = context.active_pose_bone
        has_ik = pose_bone is not None and any(
            c.type == "IK" and c.name.startswith(CONSTRAINT_PREFIX) for c in pose_bone.constraints
        )

        row = layout.row(align=True)
        row.operator(SCFILE_OT_toggle_ik.bl_idname, text="IK On/Off")
        sub = row.row(align=True)
        sub.operator(SCFILE_OT_toggle_ik.bl_idname, text="All").all_chains = True

        row = layout.row(align=True)
        row.operator(SCFILE_OT_select_ik_controls.bl_idname, text="Select target")
        sub = row.row(align=True)
        sub.operator(SCFILE_OT_select_ik_controls.bl_idname, text="All").all_controls = True

        if has_ik:
            box = layout.box()
            box.label(text="IK drives this limb", icon="CONSTRAINT")
            box.label(text="SPHERE = hand/foot target. Move it, not the bones.")
            box.label(text="CUBE = pole on the joint. Move it to twist the bend.")
            box.label(text="Select a bone, then 'Select target'.")
            box.label(text="Use IK On/Off to pose the whole limb in FK.")

        layout.label(text="Export with: scfile convert --ik-json", icon="BLANK1")


def _menu_import(self, context: bpy.types.Context):
    self.layout.operator(SCFILE_OT_import_ik_json.bl_idname, text="SCFile IK Rig (.json)")


classes = (
    SCFILE_OT_import_ik_json,
    SCFILE_OT_toggle_ik,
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
