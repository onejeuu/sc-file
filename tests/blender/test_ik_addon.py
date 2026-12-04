"""Blender-bound checks for the IK sidecar and the add-on.

These tests use the official ``bpy`` wheel, which ships the Blender Python API
without the editor. They are skipped when ``bpy`` is not installed.
"""

import importlib.util
import json
import math
import sys
from pathlib import Path
from types import ModuleType

import pytest
from tests.fixtures import ASSETS

from scfile.convert import manual
from scfile.formats import GlbEncoder, McsbDecoder
from scfile.options import Options


ADDON = Path(__file__).parents[2] / "tools" / "blender" / "scfile_ik.py"
SOURCE = ASSETS / "formats/models/source/model_v15.mcsb"


@pytest.fixture(scope="module")
def bpy() -> ModuleType:
    return pytest.importorskip("bpy", reason="bpy (Blender Python API) is not installed")


def _load_addon():
    spec = importlib.util.spec_from_file_location("scfile_ik", ADDON)
    module = importlib.util.module_from_spec(spec)
    sys.modules["scfile_ik"] = module
    spec.loader.exec_module(module)
    module.register()
    return module


def _imported(bpy, glb: Path):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=str(glb))
    return next(obj for obj in bpy.context.scene.objects if obj.type == "ARMATURE")


def _head(bpy, arm, name):
    evaluated = arm.evaluated_get(bpy.context.evaluated_depsgraph_get())
    return evaluated.pose.bones[name].head.copy()


@pytest.fixture
def rig(bpy, tmp_path: Path):
    glb = tmp_path / "model.glb"
    manual(McsbDecoder, GlbEncoder, SOURCE, glb, Options(ik=True))

    sidecar = glb.with_name("model.ik.json")
    document = json.loads(sidecar.read_text(encoding="utf-8"))

    module = _load_addon()
    arm = _imported(bpy, glb)
    bpy.context.view_layer.objects.active = arm
    arm.select_set(True)

    result = bpy.ops.scfile.import_ik_json(filepath=str(sidecar))
    assert result == {"FINISHED"}, result

    yield module, arm, document

    module.unregister()


def test_addon_registers(bpy) -> None:
    module = _load_addon()
    assert module.bl_info["name"]
    assert hasattr(bpy.ops.scfile, "import_ik_json")
    module.unregister()


def test_rest_pose_preserved(bpy, rig) -> None:
    _, arm, document = rig

    for chain in document["chains"]:
        _, lower = chain["bones"]
        rest = arm.data.bones[lower].head_local.copy()

        bpy.context.view_layer.update()

        assert (_head(bpy, arm, lower) - rest).length < 2e-3


def test_target_reached(bpy, rig) -> None:
    _, arm, document = rig

    for chain in document["chains"]:
        upper, lower = chain["bones"]
        ik = chain["ik_bone"]
        constraint = next(c for c in arm.pose.bones[ik].constraints if c.type == "IK")

        root = arm.data.bones[upper].head_local.copy()
        joint = arm.data.bones[lower].head_local.copy()
        pole = arm.data.bones[chain["pole"]["bone"]].head_local.copy()
        length = arm.data.bones[upper].length + arm.data.bones[lower].length

        direction = (joint - root).normalized()
        sideways = pole - root
        sideways = sideways - direction * sideways.dot(direction)
        sideways.normalize()

        target = constraint.target
        world = arm.matrix_world @ (root + (direction * 0.55 + sideways * 0.5).normalized() * (length * 0.72))
        from mathutils import Matrix

        target.matrix_world = Matrix.Translation(world)
        bpy.context.view_layer.update()

        tip = arm.evaluated_get(bpy.context.evaluated_depsgraph_get()).pose.bones[lower].tail
        tip_world = arm.matrix_world @ tip
        target_world = target.matrix_world.translation
        assert (tip_world - target_world).length < 2e-3, (tip_world - target_world).length

        posed_joint = arm.matrix_world @ _head(bpy, arm, lower)
        axis = (target_world - (arm.matrix_world @ root)).normalized()
        joint_side = posed_joint - root
        joint_side = joint_side - axis * joint_side.dot(axis)
        pole_side = pole - root
        pole_side = pole_side - axis * pole_side.dot(axis)

        # The elbow/knee must stay on the pole-helper side, never flip.
        assert joint_side.normalized().dot(pole_side.normalized()) > 0.2


def test_lengths_preserved(bpy, rig) -> None:
    _, arm, document = rig

    for chain in document["chains"]:
        ik = chain["ik_bone"]
        constraint = next(c for c in arm.pose.bones[ik].constraints if c.type == "IK")
        upper, lower = chain["bones"]

        from mathutils import Vector

        constraint.target.matrix_world.translation += Vector((0.05, 0.05, 0.05))
        bpy.context.view_layer.update()

        evaluated = arm.evaluated_get(bpy.context.evaluated_depsgraph_get())
        upper_arm = evaluated.pose.bones[upper]
        lower_arm = evaluated.pose.bones[lower]

        assert (upper_arm.tail - upper_arm.head).length == pytest.approx(arm.data.bones[upper].length, abs=2e-3)
        assert (lower_arm.tail - lower_arm.head).length == pytest.approx(arm.data.bones[lower].length, abs=2e-3)


def test_reimport_is_idempotent(bpy, rig, tmp_path: Path) -> None:
    _, arm, document = rig
    sidecar = tmp_path / "model.ik.json"

    for _ in range(2):
        bpy.ops.scfile.import_ik_json(filepath=str(sidecar))

    constraints = sum(
        1 for pose_bone in arm.pose.bones for c in pose_bone.constraints if c.name.startswith("scfile_ik_")
    )
    helpers = [obj for obj in bpy.data.objects if obj.name.startswith("SCFILE_IK_")]

    assert constraints == len(document["chains"])
    assert len(helpers) == len(document["chains"]) * 3


def test_controls_follow_shoulder(bpy, rig) -> None:
    """The target must be parented to a bone outside the chain.

    An armature-parented target stays in place, so rotating the shoulder drags
    the limb towards a fixed point and it slides like a piston.
    """

    _, arm, document = rig

    for chain in document["chains"]:
        constraint = next(
            c
            for c in arm.pose.bones[chain["ik_bone"]].constraints
            if c.type == "IK"
        )

        controls = [constraint.target]

        cube = bpy.data.objects.get(f"SCFILE_IK_{chain['name']}_POLE")
        assert cube is not None
        controls.append(cube)

        for control in controls:
            assert control is not None
            assert control.parent == arm
            assert control.parent_type == "BONE"
            # Must be anchored to the bone that owns the chain, not inside it.
            assert control.parent_bone not in chain["bones"]

        upper = chain["bones"][0]
        anchor = arm.data.bones[upper].parent
        if anchor is not None:
            assert constraint.target.parent_bone == anchor.name


def test_shoulder_does_not_piston(bpy, rig) -> None:
    _, arm, document = rig

    for chain in document["chains"]:
        upper, lower = chain["bones"]
        anchor = arm.data.bones[upper].parent
        if anchor is None:
            continue

        def span() -> float:
            evaluated = arm.evaluated_get(bpy.context.evaluated_depsgraph_get())
            hand = evaluated.pose.bones[lower].tail.copy()
            root = evaluated.pose.bones[upper].head.copy()
            return (hand - root).length

        bpy.context.view_layer.update()
        rest = span()

        pose_bone = arm.pose.bones[anchor.name]
        pose_bone.rotation_mode = "XYZ"
        pose_bone.rotation_euler = (0.0, 0.0, 0.4)
        bpy.context.view_layer.update()

        moved = span()

        pose_bone.rotation_euler = (0.0, 0.0, 0.0)
        bpy.context.view_layer.update()

        # The limb must move as a rigid unit, not collapse towards the anchor.
        assert moved == pytest.approx(rest, abs=2e-3), (rest, moved)


SYNTHETIC = {
    "schema": "scfile.ik/1",
    "armature": "Armature",
    "chains": [
        {
            "name": "leg.left",
            "bones": ["upper", "lower"],
            "ik_bone": "lower",
            "chain_count": 2,
            "target": {"bone": "foot"},
            "pole": {"bone": "helper"},
        }
    ],
}


@pytest.fixture
def synthetic(bpy, tmp_path: Path):
    """A minimal two-bone chain, independent of the bundled model assets."""

    bpy.ops.wm.read_factory_settings(use_empty=True)

    data = bpy.data.armatures.new("Armature")
    arm = bpy.data.objects.new("Armature", data)
    bpy.context.scene.collection.objects.link(arm)
    bpy.context.view_layer.objects.active = arm
    arm.select_set(True)

    bpy.ops.object.mode_set(mode="EDIT")
    bones = data.edit_bones

    pelvic = bones.new("pelvic")
    pelvic.head = (0.0, 0.0, 1.1)
    pelvic.tail = (0.0, 0.0, 1.0)

    upper = bones.new("upper")
    upper.head = (0.0, 0.0, 1.0)
    upper.tail = (0.0, 0.0, 0.6)
    upper.parent = pelvic

    lower = bones.new("lower")
    lower.head = (0.0, 0.0, 0.6)
    lower.tail = (0.0, 0.0, 0.2)
    lower.parent = upper

    helper = bones.new("helper")
    helper.head = (0.0, 0.1, 0.6)
    helper.tail = (0.0, 0.1, 0.5)
    helper.parent = upper

    target = bones.new("foot")
    target.head = (0.0, 0.0, 0.2)
    target.tail = (0.0, 0.0, 0.1)
    target.parent = lower

    toe = bones.new("toe")
    toe.head = (0.0, 0.0, 0.1)
    toe.tail = (0.0, 0.06, 0.06)
    toe.parent = target

    bpy.ops.object.mode_set(mode="OBJECT")

    sidecar = tmp_path / "synthetic.ik.json"
    sidecar.write_text(json.dumps(SYNTHETIC), encoding="utf-8")

    module = _load_addon()
    bpy.context.view_layer.objects.active = arm
    arm.select_set(True)
    assert bpy.ops.scfile.import_ik_json(filepath=str(sidecar)) == {"FINISHED"}

    yield module, arm

    module.unregister()


def _constraint(arm):
    return next(c for c in arm.pose.bones["lower"].constraints if c.type == "IK")


def test_pole_cube_sits_on_helper_bone(bpy, synthetic) -> None:
    """The visible cube must sit exactly on the pole helper bone."""

    _, arm = synthetic
    constraint = _constraint(arm)

    cube = bpy.data.objects.get("SCFILE_IK_leg.left_POLE")
    assert cube is not None
    assert cube.empty_display_type == "SINGLE_ARROW"

    helper = arm.matrix_world @ arm.data.bones["helper"].head_local
    assert (cube.matrix_world.translation - helper).length < 1e-4

    # The constraint follows a hidden aim, not the cube, so the cube can stay
    # on the helper without collapsing the bend plane.
    aim = constraint.pole_target
    assert aim is not None
    assert aim is not cube
    assert aim.parent == cube


def test_aim_follows_the_cube(bpy, synthetic) -> None:
    """Moving the cube must move the hidden aim with it."""

    from mathutils import Matrix, Vector

    _, arm = synthetic
    constraint = _constraint(arm)
    cube = bpy.data.objects["SCFILE_IK_leg.left_POLE"]
    aim = constraint.pole_target

    before = aim.matrix_world.translation.copy()
    moved = cube.matrix_world.copy()
    moved.translation = cube.matrix_world.translation + Vector((0.1, 0.0, 0.0))
    cube.matrix_world = moved
    bpy.context.view_layer.update()

    delta = aim.matrix_world.translation - before
    assert delta.length == pytest.approx(0.1, abs=1e-3)


def test_pole_control_is_off_axis(bpy, synthetic) -> None:
    """The hidden pole aim must sit clearly off the chain axis.

    The helper bone is almost on the limb axis, so using it directly collapses
    the bend plane. The cube stays on the helper; the aim is pushed out.
    """

    _, arm = synthetic
    constraint = _constraint(arm)
    pole = constraint.pole_target
    assert pole is not None

    root = arm.matrix_world @ arm.data.bones["upper"].head_local
    ankle = arm.matrix_world @ arm.data.bones["lower"].tail_local
    knee = arm.matrix_world @ arm.data.bones["lower"].head_local
    length = arm.data.bones["upper"].length + arm.data.bones["lower"].length

    axis = (ankle - root).normalized()
    offset = pole.matrix_world.translation - knee
    offset = offset - axis * offset.dot(axis)

    assert offset.length > length * 0.4, (offset.length, length)


def test_no_flip_along_pole_direction(bpy, synthetic) -> None:
    """Moving the target towards the pole must never flip the joint.

    With the pole helper on the chain axis the limb flipped after a few
    centimetres. Pushing the pole control out keeps the bend plane stable.
    """

    from mathutils import Matrix, Vector

    _, arm = synthetic
    constraint = _constraint(arm)
    target = constraint.target

    root = arm.matrix_world @ arm.data.bones["upper"].head_local
    ankle = arm.matrix_world @ arm.data.bones["lower"].tail_local
    length = arm.data.bones["upper"].length + arm.data.bones["lower"].length
    perp = Vector((0.0, 1.0, 0.0))

    previous = None

    for step in range(-8, 17):
        t = step / 12.0
        world = ankle + perp * (0.30 * t)
        vector = world - root
        if vector.length > length * 0.90:
            vector = vector.normalized() * length * 0.90
            world = root + vector

        target.matrix_world = Matrix.Translation(world)
        bpy.context.view_layer.update()

        evaluated = arm.evaluated_get(bpy.context.evaluated_depsgraph_get())
        knee = arm.matrix_world @ evaluated.pose.bones["lower"].head
        direction = (world - root).normalized()
        offset = knee - root
        offset = offset - direction * offset.dot(direction)
        side = offset.normalized().dot(perp) if offset.length > 1e-5 else 0.0

        if previous is not None:
            assert side * previous > -0.01, (t, side, previous)

        previous = side

    target.matrix_world = Matrix.Translation(ankle)
    bpy.context.view_layer.update()


def test_select_controls_from_chain_bone(bpy, synthetic) -> None:
    """The panel button must jump from a limb bone to its control empty."""

    _, arm = synthetic

    bpy.context.view_layer.objects.active = arm
    arm.select_set(True)
    bpy.ops.object.mode_set(mode="POSE")
    arm.data.bones.active = arm.data.bones["upper"]

    assert bpy.ops.scfile.select_ik_controls() == {"FINISHED"}
    assert bpy.context.view_layer.objects.active == _constraint(arm).target

    bpy.ops.object.mode_set(mode="OBJECT")


def test_toggle_ik(bpy, synthetic) -> None:
    """IK On/Off must disable and re-enable the chain constraint."""

    _, arm = synthetic
    constraint = _constraint(arm)

    bpy.context.view_layer.objects.active = arm
    arm.select_set(True)
    bpy.ops.object.mode_set(mode="POSE")
    arm.data.bones.active = arm.data.bones["lower"]

    assert constraint.enabled

    assert bpy.ops.scfile.toggle_ik() == {"FINISHED"}
    assert not constraint.enabled

    assert bpy.ops.scfile.toggle_ik() == {"FINISHED"}
    assert constraint.enabled

    bpy.ops.object.mode_set(mode="OBJECT")


def test_foot_controls_created(bpy, synthetic) -> None:
    """Legs get circle handles for the foot and the toe."""

    _, arm = synthetic
    foot = bpy.data.objects["SCFILE_IK_leg.left_FOOT"]
    toe = bpy.data.objects["SCFILE_IK_leg.left_TOE"]

    assert foot.empty_display_type == "CIRCLE"
    assert toe.empty_display_type == "CIRCLE"
    assert foot.parent_bone == "lower"
    assert toe.parent_bone == "foot"

    foot_constraint = next(c for c in arm.pose.bones["foot"].constraints if c.name == "scfile_ik_foot_leg.left")
    toe_constraint = next(c for c in arm.pose.bones["toe"].constraints if c.name == "scfile_ik_toe_leg.left")

    assert foot_constraint.target == foot
    assert toe_constraint.target == toe
    assert foot_constraint.enabled
    assert toe_constraint.enabled


def test_foot_control_rotates_foot(bpy, synthetic) -> None:
    """Rotating the circle must pitch the foot without touching the bone."""

    from mathutils import Quaternion

    _, arm = synthetic
    control = bpy.data.objects["SCFILE_IK_leg.left_FOOT"]
    rest = arm.data.bones["foot"].matrix_local.to_quaternion()

    control.rotation_quaternion = control.rotation_quaternion @ Quaternion((1.0, 0.0, 0.0), math.radians(25.0))
    bpy.context.view_layer.update()

    evaluated = arm.evaluated_get(bpy.context.evaluated_depsgraph_get())
    posed = evaluated.pose.bones["foot"].matrix.to_quaternion()
    angle = math.degrees(rest.rotation_difference(posed).angle)

    assert abs(angle - 25.0) < 2.0, angle


def test_foot_controls_toggle(bpy, synthetic) -> None:
    _, arm = synthetic
    constraint = next(c for c in arm.pose.bones["foot"].constraints if c.name == "scfile_ik_foot_leg.left")

    assert constraint.enabled
    assert bpy.ops.scfile.toggle_foot_controls() == {"FINISHED"}
    assert not constraint.enabled
    assert bpy.ops.scfile.toggle_foot_controls() == {"FINISHED"}
    assert constraint.enabled


def test_toggle_ik_snaps_to_fk_pose(bpy, synthetic) -> None:
    """Enabling IK after FK posing must keep the pose, not jump to the old goal."""

    _, arm = synthetic
    constraint = _constraint(arm)

    bpy.context.view_layer.objects.active = arm
    arm.select_set(True)
    bpy.ops.object.mode_set(mode="POSE")
    arm.data.bones.active = arm.data.bones["lower"]

    assert bpy.ops.scfile.toggle_ik() == {"FINISHED"}
    assert not constraint.enabled

    upper = arm.pose.bones["upper"]
    upper.rotation_mode = "XYZ"
    upper.rotation_euler = (math.radians(30.0), 0.0, 0.0)
    bpy.context.view_layer.update()

    evaluated = arm.evaluated_get(bpy.context.evaluated_depsgraph_get())
    before = arm.matrix_world @ evaluated.pose.bones["lower"].tail

    assert bpy.ops.scfile.toggle_ik() == {"FINISHED"}
    bpy.context.view_layer.update()

    evaluated = arm.evaluated_get(bpy.context.evaluated_depsgraph_get())
    after = arm.matrix_world @ evaluated.pose.bones["lower"].tail

    assert (after - before).length < 2e-3, (after - before).length
    bpy.ops.object.mode_set(mode="OBJECT")


def test_reset_restores_controls_and_pose(bpy, synthetic) -> None:
    from mathutils import Matrix, Vector

    _, arm = synthetic
    constraint = _constraint(arm)
    target = constraint.target
    rest = target.matrix_world.translation.copy()

    target.matrix_world = Matrix.Translation(target.matrix_world.translation + Vector((0.1, 0.05, 0.0)))
    upper = arm.pose.bones["upper"]
    upper.rotation_mode = "XYZ"
    upper.rotation_euler = (0.2, 0.0, 0.0)
    foot = arm.pose.bones["foot"]
    foot.rotation_mode = "XYZ"
    foot.rotation_euler = (0.25, 0.0, 0.0)
    bpy.context.view_layer.update()

    assert bpy.ops.scfile.reset_ik() == {"FINISHED"}
    bpy.context.view_layer.update()

    assert (target.matrix_world.translation - rest).length < 1e-4
    assert upper.matrix_basis == Matrix.Identity(4)
    assert foot.matrix_basis == Matrix.Identity(4)


def test_hide_helpers_and_colors(bpy, synthetic) -> None:
    _, arm = synthetic
    helper = arm.data.bones["helper"]
    pose = arm.pose.bones["helper"]

    assert helper.hide
    assert helper.hide_select
    assert tuple(pose.lock_location) == (True, True, True)
    assert tuple(pose.lock_rotation) == (True, True, True)
    assert arm.data.show_bone_colors
    assert arm.data.bones["upper"].color.palette == "CUSTOM"
    assert arm.data.bones["upper"].color.custom.normal[0] > arm.data.bones["upper"].color.custom.normal[1]

    assert bpy.ops.scfile.hide_helpers() == {"FINISHED"}
    assert not helper.hide
    assert tuple(pose.lock_location) == (False, False, False)
    assert tuple(pose.lock_rotation) == (False, False, False)


def test_check_rig_reports_every_chain(bpy, synthetic) -> None:
    _, arm = synthetic

    assert bpy.ops.scfile.check_rig() == {"FINISHED"}
    report = bpy.context.scene.get("scfile_ik_report")

    assert report
    assert "leg.left" in report


def test_select_controls_by_chain_name(bpy, synthetic) -> None:
    _, arm = synthetic

    bpy.context.view_layer.objects.active = arm
    arm.select_set(True)

    assert bpy.ops.scfile.select_ik_controls(chain_name="leg.left") == {"FINISHED"}
    assert bpy.context.view_layer.objects.active == _constraint(arm).target


def test_auto_pole_stores_angle(bpy, synthetic) -> None:
    _, arm = synthetic
    constraint = _constraint(arm)

    assert bpy.ops.scfile.auto_pole(chain_name="leg.left") == {"FINISHED"}
    assert "scfile_ik_pole_angle" in constraint.target


def test_reimport_replaces_foot_controls(bpy, synthetic, tmp_path: Path) -> None:
    """Re-importing must not stack IK, foot or toe constraints."""

    sidecar = tmp_path / "synthetic.ik.json"
    assert bpy.ops.scfile.import_ik_json(filepath=str(sidecar)) == {"FINISHED"}

    _, arm = synthetic
    ik = [c for pb in arm.pose.bones for c in pb.constraints if c.name.startswith("scfile_ik_")]

    def count(prefix: str) -> int:
        return sum(1 for constraint in ik if constraint.name.startswith(prefix))

    assert count("scfile_ik_foot_") == 1
    assert count("scfile_ik_toe_") == 1
    assert sum(1 for c in ik if c.type == "IK") == 1
    assert len([o for o in bpy.data.objects if o.name.startswith("SCFILE_IK_")]) == 5
