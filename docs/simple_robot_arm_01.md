# simple_robot_arm_01

[Example guide](../guides/simple_robot_arm_01.sgt) · [All components](../README.md)

![Control curves and joints for simple_robot_arm_01](views/simple_robot_arm_01.svg)

An IK/FK arm for a robot: a chain of hinges, every one of them turning around
a single axis and nothing else. How many hinges there are is asked when the
guide is drawn, and which axis each of them turns around is a setting, so the
same component builds a three joint gripper arm or a seven axis manipulator.

It is made to follow a skeleton that already exists: the guide is snapped on
the joints, orientation included, and every hinge takes the one rotate axis
its joint has left unlocked.

## The solver plug-in

> [!WARNING]
> The sample solver uses the internal Maya node ID `0x0007F7A1`. Another
> plug-in may use the same ID. Before sharing rigs across sites, obtain a
> globally unique ID and plan the migration of any existing binary scenes.
> [Autodesk explains how Maya stores node IDs](https://help.autodesk.com/cloudhelp/2025/ENU/MAYA-API-REF/cpp_ref/class_m_type_id.html).
> For an arm built with native nodes, use [simple_robot_arm_02](simple_robot_arm_02.md).

The IK is solved by `simpleHingeIk`, a node from a Python plug-in that ships
with the component:

```
components/simple_robot_arm_01/plugin/simpleHingeIk.py
```

The build loads it by itself. A **saved rig needs it again when it is
opened**, so put that folder on the plug-in path, in `Maya.env`:

```
MAYA_PLUG_IN_PATH = C:\rigging\mgear-simple-components\components\simple_robot_arm_01\plugin
```

Maya's own solvers do not work on a chain like this. Measured on the arm of
the robot, 12 goals around its rest pose:

| solver | worst miss | |
| --- | --- | --- |
| `ikRPsolver`, `ikSCsolver` | about 13.7 units | solve as if the joints were free, then drop the locked axes |
| `ikMCsolver` | 0.18 units on 11 of them, 1.9 on one | reaches, but walks from the pose of the frame before: back on the rest goal the arm is 9 degrees off the rest pose |
| `simpleHingeIk` | 0.0001 units | the pose depends on the goal alone |

## The guide

| locator | meaning |
| --- | --- |
| `root`, `0_loc` ... | the hinges, from the body out. The joint keeps the **orientation** of its locator, shown by the axis drawn on it |
| the last `#_loc` | the end of the arm, the hand. Not a hinge; the IK control is drawn here |

Nothing is derived from the direction of the bones. A hinge turns around one
of the three axes of its own locator, so rotating the locator is aiming the
hinge.

The guide can be drawn bent or straight. A guide with the **elbow bent**
says by itself which way the arm folds. A guide drawn **straight**, the way a
robot is usually modelled, cannot: set *Folds Towards* in the settings, and
if the arm folds the wrong way pick the other side. Left on Auto a straight
guide takes the positive turn of the elbow hinge and the build says so.

The hinge axes are the thing to get right. A hinge set to the wrong axis of
its locator still builds, and gives an arm that cannot reach where it is
asked to go and throws its elbow about trying. **Match To Selected Joints**
sets the orientations and the axes together, straight off the joints.

### Component settings

| setting | meaning |
| --- | --- |
| **Hinges** | one row per hinge: the axis it turns around, X, Y or Z of its locator |
| **Match To Selected Joints** | select the joints of an existing arm, from the first hinge to the end joint - or only the first one, and the chain below it is followed - and press. The locators are snapped on them and each hinge takes the rotate axis its joint has left unlocked. The guide must have been drawn with as many locators as the chain has joints after the first |
| **Elbow Hinge** | which hinge is the elbow. *Auto* picks the one that does the reaching: the hinge whose folding brings the end of the arm in the furthest. It does not depend on how the guide is bent |
| **Folds Towards** | which way the elbow folds. *Auto* reads it off the bend of the guide; a straight guide needs it set to the positive or the negative turn of the elbow hinge |
| **The Elbow Folds One Way Only** | on by default: the elbow stops where the arm is stretched out and cannot bend back past it, in IK and on its FK control alike |
| **Pole Vector Control** | on by default: builds `upv_ctl`. Off, the elbow is steered by the FK controls |
| **Default Fk/Ik Blend** | `0` = FK, `1` = IK |
| **The End Joint Turns Freely** | on: the end of the arm has a control of its own, free on three axes, and follows the orientation of the IK control. Off: it is rigid to the last hinge and the IK control only translates |
| **Control Size** | icon size, relative to the average bone length |
| **IK Reference Array** | the spaces the IK control can follow, as in the mGear limbs |

The same match is available from a script:

```python
from simple_robot_arm_01 import guide
guide.match_guide_to_joints("arm_L0_root", ["joint3"])
```

## The built rig

| control | channels | drives |
| --- | --- | --- |
| `fk<i>_ctl` | the one rotate axis of its hinge | that hinge. A ring around the axis it turns on |
| `tip_ctl` | `rx` `ry` `rz` | the end joint, on top of whatever the IK gives it |
| `ik_ctl` | `t` `r` | where the end of the arm goes, and how it is turned |
| `upv_ctl` | `t` | the pole vector: with the blend on IK the elbow leans towards it |

Joints: `0` ... `n-1`, one per hinge, and `tip`. They land on the guide
locators with the orientation of the locators, so on a matched guide they
land on the skeleton.

### Animation channels

| channel | meaning |
| --- | --- |
| `blend` (UI host) | `0` = FK, `1` = IK |
| `pole` (UI host) | the pole vector, on or off. Off hands the elbow to the FK controls |
| `ikref` (UI host) | the space of the IK control, when more than one is listed |
| `outOfReach` (on `ik_ctl`) | a reading, not a setting: how far the end of the arm is left from the control. Zero while the goal is within reach |

## The elbow

Two things keep it where an arm has it.

**A limit.** A chain of hinges does not know which way an arm folds: the
solver is as happy to reach a point with the elbow bent backwards as
forwards. So the elbow hinge is given a stop where the arm is stretched out,
and half a turn from there on the side the guide is bent to. On the arm of
the robot that is `-35.63 .. 144.37` degrees, the guide having its elbow
35.6 degrees off straight. The solver takes a hinge that is on its stop out
of the step and lets the others make up for it; the FK control of the elbow
gets the same limit, so neither mode can bend it back.

**A folded start.** An arm stretched out straight is the one pose an IK
solve cannot start from: no turn of any hinge brings the hand closer to the
shoulder, so nothing says which way to fold. Every solve therefore starts
with the elbow folded 30 degrees to its side, the way a Maya IK chain has its
preferred angle. A pose that already has the end on the IK control is
returned as it is, so the build pose stays the build pose.

**A pole vector.** `upv_ctl`, with a line drawn to the elbow. The arm has one
hinge more than a position needs, so the end can stay on the IK control while
the elbow swings around. The solver uses that room to turn the arm about the
line from the upper arm to the hand until the plane the elbow folds in goes
through the pole control - the plane of a two bone IK.

That plane is read off the **axis of the elbow hinge**, which is square to
it, and not off where the elbow is. An arm stretched out has its elbow on the
line and no side to measure, but its hinge still has an axis: so the pole
vector holds all the way to a straight arm and past its reach, and the arm
does not roll over as it straightens. Move the pole with the arm straight and
the arm rolls about its own length to face it.

The control is built where the arm of the guide pose is already turned to it,
so building the rig does not shift the arm.

## One chain, two layers

There is no FK chain and IK chain to blend between. Every hinge is one stack:

```
fk<i>_npo        the rest frame of the hinge
  fk<i>_ik       what the IK adds, on the hinge axis
    fk<i>_ctl    the FK control
      fk<i+1>_npo ...
```

The solver is handed the angles of the FK controls as the pose to start from
and gives back the angles that put the end on the IK control. The layer above
each control gets the difference, times the blend:

```
hinge = fk + (solved - fk) * blend
```

which is the blend of the two, with the controls riding the result: they sit
on the arm in both modes.

It also makes the FK controls the handle on what the IK leaves open:

- **Rolls.** A hinge that cannot move the end at all - a roll along the
  forearm - is not touched by the solver. Its FK control works as it is, in
  both modes.
- **The elbow, with the pole vector off.** The solver then settles on the
  pose nearest to the one it started from, so turning an FK control with the
  blend on IK swings the arm around while the end stays on the IK control.

## Notes

- Verified on the arm of the robot, six hinges on `x, x, y, z, y, y`. The rig
  joints land on the skeleton to `0.000000`, orientation included. Over 40
  goals the end is at most `0.00008` from the control, and no hinge shows any
  rotation off its own axis. The same goal reached after ten others gives the
  same angles to the eighth decimal.
- A goal out of reach stretches the arm out towards it and stops: the solve
  only ever takes a step that brings the end closer, so it cannot thrash.
- The elbow limit, over 60 goals thrown all around the robot: without it the
  elbow came out bent backwards on 8 of them, with it on none, and every goal
  that was within reach was still reached. The FK control of the elbow set to
  `-90` holds `-35.63`.
- The pole vector, swung all the way round the arm: the elbow stays within
  1.3 degrees of the side the control is on, with the end on the IK control
  and no hinge off its axis. At the build pose the joints read zero with it
  on.
- Straightening, with the pole pulled 14 units to one side and the hand drawn
  from 0.8 to 1.2 of the reach in steps of a third of a percent: the axis of
  the elbow hinge turns 0.12 degrees at the most in one step. The first
  version of the pole vector pulled the elbow towards the control as a point,
  which fades out as the arm straightens and was skipped on a straight one:
  the same test had the arm roll over by 23 to 32 degrees in the one step
  where it went straight.
- One solve takes about 1 ms with the pole vector and the limit on, measured
  on the solver alone, within reach and out of it. With the
  blend on FK it is skipped.
- The arm drawn straight, the way it stands in the robot scene, with the IK
  control wandered around the shoulder for 1500 steps of 0.15: the elbow
  never left its limit, moved 0.26 at the most in one step, and the end
  stayed on the control. The same walk before the folded start and the limit:
  the elbow bent backwards on 244 of 3000 steps and jumped by more than a
  unit on 23.
- What is left is the shoulder itself. With the arm raised out sideways to
  where the upper arm lines up with the axis of the first hinge, the shoulder
  locks the way a gimbal does, and the elbow can snap over as the hand passes
  through: 2 steps in 9000 of a walk over the whole reach. That is the
  mechanism, not the solve; a real arm built this way has the same spot.
- Tried and dropped: the first hinge aimed at the IK control and the IK
  solved from the second one on. An aimed hinge cannot make up for the elbow
  folding, so pulling the hand in by 8 units threw the elbow 10 units
  sideways, and on the straight arm the walk missed the control by up to 4.5.
- The pole control follows the body the arm is parented to. It has no space
  switch of its own: the IK reference array is for the IK control only.
- Both sides build from the standard mGear mirror (`Duplicate Symmetry`).
  The frame of a mirrored locator is left handed; it is negated on all three
  axes, so both arms answer the same rotation values with mirrored poses and
  the joints carry no negative scale. The IK control declares its three
  translate channels as the mirrored ones.
- The arm example faces +Z. For Duplicate Symmetry, place the character across the YZ mirror plane or match each side to its own joints.
- Two arms on one UI host share the `blend` channel: that is how mGear names
  channels by default. Give each arm its own UI host, or turn on the classic
  channel names in the guide settings, to switch them one by one.
- Not built: limits on the hinges other than the elbow, and an IK/FK
  match. The settings window was not
  opened in a live Maya; the tests run headless, where it cannot be.
