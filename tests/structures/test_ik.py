import numpy as np

from scfile.content import models as S


def bone(
    index: int,
    name: str,
    parent_id: int = S.ROOT_BONE_ID,
    position: tuple[float, float, float] = (0.0, 0.0, 0.0),
    tail: tuple[float, float, float] = (0.0, 0.0, 0.0),
) -> S.SkeletonBone:
    return S.SkeletonBone(
        id=index,
        name=name,
        parent_id=parent_id,
        position=np.array(position, dtype=np.float32),
        tail=np.array(tail, dtype=np.float32),
    )


def rig() -> S.ModelSkeleton:
    return S.ModelSkeleton(
        bones=[
            bone(0, "root", tail=(0.0, 0.76, 0.0)),
            bone(1, "pelvic", 0, (0.0, 0.76, 0.0)),
            bone(2, "spine", 1, (0.0, 1.12, 0.0)),
            bone(3, "breast", 2, (0.0, 1.387, 0.0), tail=(0.0, 0.093, 0.0)),
            bone(4, "l_arm", 3, (-0.07, 1.449, 0.0)),
            bone(5, "l_forearm", 4, (-0.07, 1.2, 0.0)),
            bone(6, "l_hand", 5, (-0.07, 1.0, 0.0)),
            bone(7, "l_elbow_helper", 4, (-0.1, 1.3, 0.0)),
            bone(8, "l_inner_elbow_helper", 4, (-0.2, 1.3, 0.0)),
            bone(9, "r_leg", 1, (0.1, 0.76, 0.0)),
            bone(10, "r_calf", 9, (0.1, 0.4, 0.0)),
            bone(11, "r_foot", 10, (0.1, 0.1, 0.0)),
            bone(12, "r_knee_helper", 9, (0.15, 0.45, 0.0)),
            bone(13, "r_knee_inner_helper", 9, (0.2, 0.45, 0.0)),
            bone(14, "r_toe", 11, (0.1, 0.05, 0.0)),
            bone(15, "l_leg", 1, (-0.1, 0.76, 0.0)),
            bone(16, "l_calf", 15, (-0.1, 0.4, 0.0)),
            bone(17, "l_foot", 16, (-0.1, 0.1, 0.0)),
            bone(18, "l_knee_helper", 15, (-0.15, 0.45, 0.0)),
            bone(19, "l_ball_helper", 16, (-0.1, 0.08, 0.0)),
            bone(20, "l_toe", 17, (-0.1, 0.05, 0.0)),
        ]
    )


def test_tokens_and_side() -> None:
    assert S.bone_tokens("l_inner_elbow_helper") == ("l", "inner", "elbow", "helper")
    assert S.bone_tokens("LeftArm") == ("left", "arm")
    assert S.bone_side("r_foot") == "right"
    assert S.bone_side("LeftArm") == "left"
    assert S.bone_side("spine") is None


def test_chains() -> None:
    result = S.build_ik_rig(rig(), "hound.mcsb")
    chains = {chain.name: chain for chain in result.chains}

    assert set(chains) == {"arm.left", "leg.right", "leg.left", "spine"}

    arm = chains["arm.left"]
    assert arm.kind == "arm"
    assert arm.side == "left"
    assert arm.bones == ["l_arm", "l_forearm"]
    assert arm.ik_bone == "l_forearm"
    assert arm.chain_count == 2
    assert arm.target.bone == "l_hand"
    assert np.allclose(arm.target.position, [-0.07, 1.0, 0.0])
    assert arm.pole.bone == "l_elbow_helper"
    assert arm.pole.candidates == ["l_elbow_helper", "l_inner_elbow_helper"]
    assert np.allclose(arm.pole.position, [-0.1, 1.3, 0.0])
    assert arm.anchor == "breast"

    leg = chains["leg.right"]
    assert leg.bones == ["r_leg", "r_calf"]
    assert leg.target.bone == "r_foot"
    assert leg.pole.bone == "r_knee_helper"
    assert leg.pole.candidates == ["r_knee_helper", "r_knee_inner_helper"]

    spine = chains["spine"]
    assert spine.kind == "spine"
    assert spine.side is None
    assert spine.bones == ["spine", "breast"]
    assert spine.ik_bone == "breast"
    assert np.allclose(spine.target.position, [0.0, 1.48, 0.0])
    assert spine.pole.bone is None
    assert spine.anchor == "pelvic"

    assert result.pelvis == "pelvic"

    assert [helper.name for helper in result.helpers] == [
        "l_elbow_helper",
        "l_inner_elbow_helper",
        "r_knee_helper",
        "r_knee_inner_helper",
        "l_knee_helper",
        "l_ball_helper",
    ]


def test_scaler_target() -> None:
    skeleton = S.ModelSkeleton(
        bones=[
            bone(0, "root"),
            bone(1, "left_arm", 0),
            bone(2, "left_forearm", 1),
            bone(3, "left_arm_scaler", 2),
            bone(4, "left_elbow_helper", 1),
        ]
    )

    chains = S.build_ik_rig(skeleton, "model.mcsb").chains

    assert len(chains) == 1
    assert chains[0].name == "arm.left"
    assert chains[0].target.bone == "left_arm_scaler"
    assert chains[0].pole.bone == "left_elbow_helper"


def test_no_chains() -> None:
    skeleton = S.ModelSkeleton(
        bones=[
            bone(0, "root"),
            bone(1, "child", 0),
            bone(2, "grandchild", 1),
        ]
    )

    result = S.build_ik_rig(skeleton, "model.mcsb")

    assert not result.chains
    assert not result.helpers


def test_document() -> None:
    document = S.build_ik_rig(rig(), "hound.mcsb").to_dict()

    assert document["schema"] == S.IK_SCHEMA
    assert document["source"] == "hound.mcsb"
    assert document["pelvis"] == "pelvic"
    assert len(document["bones"]) == 21
    assert len(document["chains"]) == 4
    assert np.allclose(document["chains"][0]["target"]["position"], [-0.07, 1.0, 0.0])
    assert document["chains"][0]["pole_angle"] is None


def test_pelvis_prefers_actual_hip_bone() -> None:
    skeleton = S.ModelSkeleton(
        bones=[
            bone(0, "root"),
            bone(1, "pelvic", 0, (0.0, 0.76, 0.0)),
            bone(2, "pelvic_0", 1, (0.0, 0.8, 0.0)),
            bone(3, "spine", 2, (0.0, 1.12, 0.0)),
            bone(4, "breast", 3, (0.0, 1.387, 0.0)),
            bone(5, "neck", 4, (0.0, 1.5, 0.0)),
        ]
    )

    result = S.build_ik_rig(skeleton, "model.mcsb")

    assert result.pelvis == "pelvic_0"

    spine = next(chain for chain in result.chains if chain.name == "spine")

    assert spine.anchor == "pelvic_0"
    assert spine.target.bone == "neck"


def test_creature_anatomy_names() -> None:
    skeleton = S.ModelSkeleton(
        bones=[
            bone(0, "root"),
            bone(1, "pelvis", 0, (0.0, 0.7, 0.0)),
            bone(2, "spine_0", 1, (0.0, 0.8, 0.2)),
            bone(3, "spine_1", 2, (0.0, 0.9, 0.4)),
            bone(4, "neck", 3),
            bone(5, "l_humerus", 3, (-0.2, 0.7, 0.5)),
            bone(6, "l_ulna", 5, (-0.2, 0.5, 0.5)),
            bone(7, "l_carpal", 6, (-0.2, 0.3, 0.5)),
            bone(8, "l_metacarpal", 7, (-0.2, 0.1, 0.5)),
            bone(9, "r_humerus", 3, (0.2, 0.7, 0.5)),
            bone(10, "r_ulha", 9, (0.2, 0.5, 0.5)),
            bone(11, "r_carpal", 10, (0.2, 0.3, 0.5)),
            bone(12, "l_femur", 1, (-0.2, 0.6, 0.0)),
            bone(13, "l_fibula", 12, (-0.2, 0.4, 0.0)),
            bone(14, "l_tarsal", 13, (-0.2, 0.2, 0.0)),
            bone(15, "l_metatarsal", 14, (-0.2, 0.1, 0.0)),
            bone(16, "r_femur", 1, (0.2, 0.6, 0.0)),
            bone(17, "r_fibula", 16, (0.2, 0.4, 0.0)),
            bone(18, "r_tarsal", 17, (0.2, 0.2, 0.0)),
        ]
    )

    result = S.build_ik_rig(skeleton, "mob.mcsb")
    chains = {chain.name: chain for chain in result.chains}

    assert set(chains) == {"arm.left", "arm.right", "leg.left", "leg.right", "spine"}

    assert chains["arm.left"].bones == ["l_humerus", "l_ulna"]
    assert chains["arm.left"].target.bone == "l_carpal"
    assert chains["arm.right"].bones == ["r_humerus", "r_ulha"]
    assert chains["leg.left"].bones == ["l_femur", "l_fibula"]
    assert chains["leg.left"].target.bone == "l_tarsal"
    assert chains["spine"].bones == ["spine_0", "spine_1"]
    assert result.pelvis == "pelvis"


def test_knee_joint_is_skipped() -> None:
    skeleton = S.ModelSkeleton(
        bones=[
            bone(0, "root"),
            bone(1, "pelvis", 0, (0.0, 0.7, 0.0)),
            bone(2, "l_thigh", 1, (-0.2, 0.6, 0.0)),
            bone(3, "l_knee", 2, (-0.2, 0.4, 0.0)),
            bone(4, "l_calf", 3, (-0.2, 0.3, 0.0)),
            bone(5, "l_foot", 4, (-0.2, 0.1, 0.0)),
            bone(6, "l_toe", 5, (-0.2, 0.05, 0.1)),
        ]
    )

    chains = S.build_ik_rig(skeleton, "mob.mcsb").chains

    assert len(chains) == 1
    assert chains[0].bones == ["l_thigh", "l_calf"]
    assert chains[0].ik_bone == "l_calf"
    assert chains[0].target.bone == "l_foot"


def test_geometric_mirrored_limbs() -> None:
    skeleton = S.ModelSkeleton(
        bones=[
            bone(0, "joint13", position=(0.0, 0.8, 0.0)),
            bone(1, "joint14", 0, (0.0, 0.8, 0.2)),
            bone(2, "tail_0", 0, (0.0, 0.7, -0.4)),
            bone(3, "tail_1", 2, (0.0, 0.6, -0.5)),
            bone(4, "tail_2", 3, (0.0, 0.5, -0.6)),
            bone(5, "tail_3", 4, (0.0, 0.4, -0.7)),
            bone(6, "joint3", 0, (0.2, 0.6, 0.0)),
            bone(7, "joint4", 6, (0.2, 0.5, 0.0)),
            bone(8, "joint5", 7, (0.2, 0.3, 0.0)),
            bone(9, "joint6", 8, (0.2, 0.1, 0.0)),
            bone(10, "joint8", 0, (-0.2, 0.6, 0.0)),
            bone(11, "joint9", 10, (-0.2, 0.5, 0.0)),
            bone(12, "joint10", 11, (-0.2, 0.3, 0.0)),
            bone(13, "joint11", 12, (-0.2, 0.1, 0.0)),
        ]
    )

    result = S.build_ik_rig(skeleton, "boar.mcsb")
    chains = {chain.name: chain for chain in result.chains}

    assert set(chains) == {"leg.left", "leg.right"}
    assert chains["leg.right"].bones == ["joint3", "joint4"]
    assert chains["leg.right"].target.bone == "joint5"
    assert chains["leg.left"].bones == ["joint8", "joint9"]
    assert result.pelvis == "joint13"


def test_jiggle_chains() -> None:
    skeleton = S.ModelSkeleton(
        bones=[
            bone(0, "root"),
            bone(1, "pelvic_0", 0, (0.0, 0.8, 0.0)),
            bone(2, "l_front_jiggle_start", 1, (-0.2, 0.7, 0.0)),
            bone(3, "l_front_jiggle_0", 2, (-0.2, 0.5, 0.0)),
            bone(4, "l_front_jiggle_1", 3, (-0.2, 0.3, 0.0)),
            bone(5, "r_front_jiggle_start", 1, (0.2, 0.7, 0.0)),
            bone(6, "r_front_jiggle_0", 5, (0.2, 0.5, 0.0)),
            bone(7, "back_jiggle_start", 1, (0.0, 0.7, 0.1)),
            bone(8, "back_jiggle_0", 7, (0.0, 0.5, 0.1)),
            bone(9, "r_back_jiggle_0", 8, (0.1, 0.4, 0.1)),
            bone(10, "l_back_jiggle_0", 8, (-0.1, 0.4, 0.1)),
            bone(11, "bag_jiggle_jnt", 1, (0.3, 0.9, 0.0)),
            bone(12, "head_top_cluster_0_0", 0, (0.0, 1.9, 0.0)),
            bone(13, "head_top_cluster_0_1", 12, (0.0, 1.8, 0.1)),
            bone(14, "veil_0_0", 0, (0.0, 1.7, -0.2)),
            bone(15, "veil_0_1", 14, (0.0, 1.5, -0.3)),
        ]
    )

    result = S.build_ik_rig(skeleton, "model.mcsb")
    jiggle = {entry.name: entry for entry in result.jiggle}

    assert set(jiggle) == {
        "l_front_jiggle",
        "r_front_jiggle",
        "back_jiggle",
        "bag_jiggle",
        "head_top_cluster_0_0",
        "veil_0_0",
    }

    front = jiggle["l_front_jiggle"]
    assert front.start == "l_front_jiggle_start"
    assert front.anchor == "pelvic_0"
    assert front.side == "left"
    assert front.bones == ["l_front_jiggle_start", "l_front_jiggle_0", "l_front_jiggle_1"]
    assert front.kind == "chain"
    assert np.isclose(front.length, 0.4)

    back = jiggle["back_jiggle"]
    assert back.bones == [
        "back_jiggle_start",
        "back_jiggle_0",
        "r_back_jiggle_0",
        "l_back_jiggle_0",
    ]
    assert back.side is None
    assert np.isclose(back.length, 0.2 + np.hypot(0.1, 0.1))

    bag = jiggle["bag_jiggle"]
    assert bag.kind == "single"
    assert bag.side is None
    assert bag.length == 0.0

    cluster = jiggle["head_top_cluster_0_0"]
    assert cluster.bones == ["head_top_cluster_0_0", "head_top_cluster_0_1"]
    assert cluster.kind == "chain"

    veil = jiggle["veil_0_0"]
    assert veil.bones == ["veil_0_0", "veil_0_1"]
    assert veil.kind == "chain"

    kinds = {item.name: item.kind for item in result.bones}
    assert kinds["l_front_jiggle_0"] == "jiggle"
    assert kinds["head_top_cluster_0_1"] == "jiggle"
    assert kinds["veil_0_1"] == "jiggle"
    assert kinds["pelvic_0"] == "bone"
