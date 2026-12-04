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

The add-on is a standalone file and is **not** bundled with `dist/scfile.exe`.
After updating `scfile`, reinstall `tools/blender/scfile_ik.py` so Blender picks
up the new version.

## Use it

1. Import the converted `model.glb` or `model.fbx`.
2. Select the armature.
3. Open `View3D > Sidebar > SCFile` and press **Import IK JSON**.
4. Pick the matching `model.ik.json`.

The add-on creates, in a collection called **SCFile IK Controls**:

- a **SPHERE** empty at the chain target (hand, foot or the end of the limb);
- an **ARROW** empty exactly on the pole helper bone (`*_elbow_helper`,
  `*_knee_helper`), pointing towards the bending plane;
- **CIRCLE** empties for the foot and toe of every leg;
- an `IK` constraint on the lower limb bone (`*_forearm`, `*_calf`).

The controls are drawn **in front** of the mesh, so they stay clickable even
inside the body. The SPHERE and the ARROW are parented to the bone that **owns**
the chain (the shoulder for arms, the pelvis for legs), not to the armature and
not inside the chain. The foot circle follows the calf and the toe circle
follows the foot, so they stay on the joint when the leg moves. This matters:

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
- grab the **ARROW pole empty** to twist the bending plane (it sits on the pole
  helper bone at the elbow/knee);
- rotate the **CIRCLE foot empty** to pitch or roll the foot, and the **CIRCLE
  toe empty** for the toe (the circles are `Copy Rotation` handles, they do not
  move the bone);
- select any bone of the limb and press **Select target** in the `SCFile`
  sidebar to jump to its control;
- **Select target > All** selects every target at once.

To pose the whole limb by rotating bones, switch the chain to FK with the
**IK On/Off** button (select a forearm or calf bone first, or use **All**).

### Switching between FK and IK

IK overrides the chain bones, so FK editing only works with the chain disabled.
When you re-enable it, the add-on **snaps each target onto the current limb
tip** before turning the constraint back on. The pose therefore stays where you
left it instead of jumping back to the old goal.

- **Snap to pose** moves the targets onto the current limb tips without
  changing the IK state.
- **Reset pose** puts the controls and the chain bones back to the rest pose,
  and restores the stored pole angle.
- The **Chains** box lists every chain with its own checkbox, target selector,
  reset button, pole-angle slider, **Auto** pole solver and **Stretch** toggle.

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
3. The visible **ARROW** sits exactly on the pole helper bone. A hidden aim is
   pushed **0.6 × chain length** off the chain axis in the same direction, and
   the constraint follows that aim. In these rigs the helper sits almost on the
   limb axis, so using it directly collapsed the bend plane after a small
   movement and the limb flipped inside out. Because the aim is a child of the
   arrow, moving the arrow moves the bend plane with it.

The rest pose is preserved: with the target at its rest position the IK result
matches the imported pose.

If the result is still off, disable **Auto pole angle** and tune the constraint
by hand, or use the per-chain **Pole** slider / **Auto** button in the panel.

## Rig check

**Check rig** sweeps every chain and reports problems in the panel:

- `out of reach` — the target is farther than the chain can stretch;
- `straight rest chain` — the rest bones are collinear, so IK cannot pick a
  bend direction;
- `N flip(s)` — the elbow/knee crossed the pole plane during the sweep;
- `reach error` — the limb tip did not reach the target.

**Hide helpers** toggles the helper and scaler bones that IK drives and locks
them in pose mode, so they cannot be moved by hand. The panel also colours
driven bones red, targets yellow and helpers grey, and groups them into the bone
collections **SCFile IK Driven**, **SCFile IK Targets** and **SCFile Helpers**.

## Verified behaviour

The tests in `tests/blender` run the add-on on a real exported rig and on a
synthetic two-bone chain through the `bpy` wheel and assert that:

- the rest pose is preserved with IK enabled;
- a moved target is reached exactly;
- the pole ARROW sits exactly on the pole helper bone;
- the hidden pole aim is pushed clearly off the chain axis and follows the arrow;
- the elbow/knee never crosses to the wrong side of the pole, even when the
  target moves towards it;
- bone lengths never change;
- the target and pole follow the shoulder (no piston sliding);
- the limb stays rigid when the shoulder rotates;
- **Select target** jumps from a limb bone to the matching control;
- **IK On/Off** disables and re-enables the constraint;
- re-enabling IK after FK posing keeps the limb tip within 2 mm (snap);
- **Snap to pose** and **Reset pose** restore targets and chain bones;
- **Check rig** reports every chain;
- **Hide helpers** and the bone colours apply to the right bones;
- foot and toe circles are created and rotate the bones;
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
