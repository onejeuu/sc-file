# Blender IK add-on

`scfile_ik.py` reads the `*.ik.json` sidecar written by `scfile` and creates
IK constraints on an imported armature.

## Export the sidecar

```bash
scfile convert model.mcsb --skeleton --ik-json
```

The result is written next to the model:

```text
model.glb
model.ik.json
```

`--ik-json` also enables skeleton parsing, so `--skeleton` is optional. In the
desktop app the same option is available as the **IK JSON** checkbox.

## Install the add-on

1. Open Blender.
2. `Edit > Preferences > Add-ons > Install from Disk`.
3. Select `tools/blender/scfile_ik.py`.
4. Enable **SCFile IK Rig**.

## Use it

1. Import the converted `model.glb` or `model.fbx`.
2. Select the armature.
3. Open `View3D > Sidebar > SCFile` and press **Import IK JSON**.
4. Pick the matching `model.ik.json`.

The add-on creates, in a collection called **SCFile IK Controls**:

- a **SPHERE** empty at the chain target (hand, foot or the end of the limb);
- a **CUBE** empty exactly on the pole helper bone (`*_elbow_helper`,
  `*_knee_helper`);
- an `IK` constraint on the lower limb bone (`*_forearm`, `*_calf`).

The controls are drawn **in front** of the mesh, so they stay clickable even
inside the body. The SPHERE and the CUBE are parented to the bone that **owns**
the chain (the shoulder for arms, the pelvis for legs), not to the armature and
not inside the chain. This matters:

- an armature-parented goal stays fixed in space, so rotating the shoulder
  drags the limb towards it and it slides like a piston;
- a goal parented inside the chain creates a dependency cycle and the result
  becomes unreliable.

When **Fix bone lengths** is enabled (default), the chain bones are also
re-pointed at the real joints from the document. The glTF importer guesses
bone tails, so without this step IK bends the chain at the wrong place and the
limb folds into the body.

Re-running the import replaces the previous setup when **Replace previous
setup** is enabled.

## Posing: IK vs FK

While IK is enabled it drives the chain bones, so moving or rotating them by
hand has no effect. This includes the helper and scaler bones (`*_scaler`,
`*_elbow_helper`, `*_knee_helper`, `*_foot`): they live **inside** the chain, so
the solver overwrites them. They are outputs, not controls.

Use the controls instead:

- grab the **SPHERE target empty** to move the hand or foot;
- grab the **CUBE pole empty** to twist the bending plane (it sits on the pole
  helper bone at the elbow/knee);
- select any bone of the limb and press **Select target** in the `SCFile`
  sidebar to jump to its control;
- **Select target > All** selects every control at once.

To pose the whole limb by rotating bones, switch the chain to FK with the
**IK On/Off** button (select a forearm or calf bone first, or use **All**).
Switch it back to IK to keep the current pose as the new goal.

## Pole angle and flips

The source contains no IK constraints, only helper bones, and the rest pose has
perfectly straight limbs. Blender's solver refuses to bend a perfectly straight
chain at all, and ignores `pole_angle` for a collinear chain. The add-on
therefore:

1. **Fix bone lengths** re-points each chain bone at the real joint and adds a
   tiny rest bend towards the pole helper (about 2% of the chain length). This
   is enough to break the singularity; the bind pose barely changes, so the
   skinned mesh is practically unaffected.
2. **Auto pole angle** pulls the target inwards, sweeps `pole_angle` over
   `-180..180` (then refines to 0.1°), and keeps the angle whose elbow/knee
   lands on the pole side.
3. The visible **CUBE** sits exactly on the pole helper bone. A hidden aim is
   pushed **0.6 × chain length** off the chain axis in the same direction, and
   the constraint follows that aim. In these rigs the helper sits almost on the
   limb axis, so using it directly collapsed the bend plane after a small
   movement and the limb flipped inside out. Because the aim is a child of the
   cube, moving the cube moves the bend plane with it.

The rest pose is preserved: with the target at its rest position the IK result
matches the imported pose.

If the result is still off, disable **Auto pole angle** and tune the constraint
by hand.

## Verified behaviour

The tests in `tests/blender` run the add-on on a real exported rig and on a
synthetic two-bone chain through the `bpy` wheel and assert that:

- the rest pose is preserved with IK enabled;
- a moved target is reached exactly;
- the pole CUBE sits exactly on the pole helper bone;
- the hidden pole aim is pushed clearly off the chain axis and follows the cube;
- the elbow/knee never crosses to the wrong side of the pole, even when the
  target moves towards it;
- bone lengths never change;
- the target and pole follow the shoulder (no piston sliding);
- the limb stays rigid when the shoulder rotates;
- **Select target** jumps from a limb bone to the matching control;
- **IK On/Off** disables and re-enables the constraint;
- re-importing replaces the setup instead of stacking duplicates.

Install `bpy` to run them:

```bash
pip install bpy
pytest tests/blender
```

Without `bpy` they are skipped.

## Limitations

- Chains are found by name and hierarchy, not by explicit game data.
- Only two-bone limbs are detected: upper arm + forearm and thigh + calf.
- Models without separate `forearm`/`calf` bones (for example the simple
  `skat` rigs) produce no IK chains.
- The sidecar stores all bones and helper bones, but the add-on only uses
  chain, target and pole names.
