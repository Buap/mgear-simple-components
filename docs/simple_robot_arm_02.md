# simple_robot_arm_02

[Example guide](../guides/simple_robot_arm_02.sgt) · [All components](../README.md)

![Control curves and joints for simple_robot_arm_02](views/simple_robot_arm_02.svg)

The arm of the robot again, on **standard Maya nodes**. A rig built with it
and saved without its guide asks for nothing but Maya: no plug-in, no mGear.
That is what it is for - handing the rig to an animator.

`simple_robot_arm_01` solves any chain of hinges and needs its own solver
node for that. This one only builds an arm of one make, and in return Maya's
own two bone IK does the work.

| | `simple_robot_arm_01` | `simple_robot_arm_02` |
| --- | --- | --- |
| needs a plug-in | `simpleHingeIk.py` | no |
| chain | any hinges, any number | three shoulder hinges, an elbow, forearm rolls |
| end of the arm to the IK control | 0.0001 | up to 0.004, on an arm 28 long |
| pole vector | can be switched off | always on |

## The guide

The chain is drawn the same way, a root and a row of locators, but here every
one has a part to play:

| locator | part |
| --- | --- |
| `root` | shoulder, the first hinge |
| `0_loc` | shoulder, the second hinge. The upper arm starts here |
| `1_loc` | shoulder, the third hinge: the roll of the upper arm |
| `2_loc` | the elbow |
| `3_loc` ... | rolls along the forearm, as many as there are, or none |
| the last `#_loc` | the end of the arm, the hand |

Each hinge keeps the orientation of its locator and turns around one axis of
it, set in the settings or read off a skeleton with **Match To Selected
Joints**, as in the first component.

What makes it an arm is checked when the rig is built, and a guide that
breaks one of these is told which:

- the second hinge is square to the first and to the third
- the third hinge turns around the upper arm, the line from the second hinge
  to the elbow
- the elbow is square to the upper arm and to the forearm
- the forearm rolls turn around the forearm, the line from the elbow to the
  end

The rig still builds on such a guide, and the IK misses by as much as the
guide is off.

### Component settings

| setting | meaning |
| --- | --- |
| **Hinges** | one row per hinge, named by its part: the axis it turns around |
| **Match To Selected Joints** | snap the guide on a joint chain and take the free axis of every joint |
| **Folds Towards** | which way the elbow folds. *Auto* reads it off the bend of the guide; a guide drawn straight needs the positive or the negative turn of the elbow hinge picked |
| **The Elbow Folds One Way Only** | the limit on the FK control of the elbow. The IK never folds it back either way |
| **Default Fk/Ik Blend**, **The End Joint Turns Freely**, **Control Size**, **IK Reference Array** | as in the first component |

## The built rig

The same controls as the first component - `fk<i>_ctl`, `tip_ctl`, `ik_ctl`,
`upv_ctl` - and the same joints, `0` ... `n-1` and `tip`. The FK controls
ride the solved arm in both modes, and the forearm rolls answer their FK
controls whatever the blend.

One channel on the UI host, `blend`, and `ikref` when more than one space is
listed.

## How the IK works

Three hinges at the shoulder turn the upper arm any way round, so from the
second hinge on the arm is a two bone chain. A hidden one is built - two
plain joints, an `ikRPsolver`, a pole vector constraint - and the hinges are
read off it:

- **The elbow** is the angle of the elbow of that chain, whose own axis is
  laid along the elbow hinge of the arm.
- **The three shoulder hinges** are the orientation of its upper bone, split
  three ways. Three turns about three axes are Euler angles, and a
  `decomposeMatrix` hands them back once the matrix is given to it in a frame
  where the hinge axes are the X, Y and Z of a rotate order. The first hinge
  of this robot leans ten degrees off square to the third; that comes out as
  a constant turn about the second, and is taken off the answer.

One thing does not fit. The second hinge, where the two bone chain has to
start, does not sit on the axis of the first: turning the first carries it
around a circle a unit across. Where the chain starts depends on the answer.
So the chain is solved four times over, each pass starting from where the
pass before says the second hinge is. Each pass takes off about nine tenths
of what was left:

```
first hinge, pass by pass:  6.6164   6.0528   6.1017   6.0975
```

What is left after four is under 0.0001. The few thousandths the end of the
arm is off the IK control by come from the skeleton instead: its upper arm
joints are a thousandth out of line, and the solver has a tolerance of its
own.

The elbow folds one way because a two bone IK does: the preferred angle of
its elbow says which, set from *Folds Towards* or from the bend of the guide.

## Notes

- Verified on the arm of the robot, drawn straight the way it stands in its
  scene and drawn with the elbow bent, with the same results. The rig joints
  land on the skeleton and the build pose reads zero on every hinge.
- Over 1500 steps of 0.15 around the shoulder the end of the arm is at most
  0.004 from the IK control, no hinge shows any rotation off its own axis,
  the elbow never leaves its limit and never moves more than 0.21 in a step.
- The pole vector swung all the way round the arm keeps the elbow within 1.3
  degrees of its side. With the pole pulled 14 to one side and the hand let
  out from 0.8 to 1.2 of the reach, the axis of the elbow turns 0.1 degrees
  at the most in one step: the arm does not roll over as it straightens.
- **No plug-in.** The rig scene saved without the guide has one `requires`
  line, for Maya itself. Opened in a Maya with every plug-in unloaded and no
  mGear on the path, it has no unknown nodes and the IK lands.
- The guide is another matter: its display curves use a node of the mGear
  plug-in, like every Shifter guide. Delete the guide before the rig is
  handed on - or leave it, on a machine that has mGear.
- The line from the pole control to the elbow is a plain curve with two
  points driven by two matrices. mGear's own display curve is driven by that
  same plug-in node, and would have been the one thing in the rig to need it.
- The shoulder has the weak spot every three hinge shoulder has: with the arm
  raised out sideways to the horizontal the second hinge reaches a right
  angle, two of the three axes line up, and the split into three angles turns
  sharp there.
- Both sides build from the standard mGear mirror, the same way as the first
  component.
- Not built: limits on the hinges other than the elbow, an IK/FK match, and a
  space switch on the pole control. The settings window was not opened in a
  live Maya; the tests run headless, where it cannot be.
