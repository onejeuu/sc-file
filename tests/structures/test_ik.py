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
            bone(3, "breast", 2, (0.0, 1.387, 0.0)),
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

    assert set(chains) == {"arm.left", "leg.right", "leg.left"}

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

    leg = chains["leg.right"]
    assert leg.bones == ["r_leg", "r_calf"]
    assert leg.target.bone == "r_foot"
    assert leg.pole.bone == "r_knee_helper"
    assert leg.pole.candidates == ["r_knee_helper", "r_knee_inner_helper"]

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
    assert len(document["bones"]) == 21
    assert len(document["chains"]) == 3
    assert np.allclose(document["chains"][0]["target"]["position"], [-0.07, 1.0, 0.0])
    assert document["chains"][0]["pole_angle"] is None
