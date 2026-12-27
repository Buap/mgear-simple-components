# simple_robot_leg_01

[Example guide](../guides/simple_robot_leg_01.sgt) · [All components](../README.md)

![Control curves and joints for simple_robot_leg_01](views/simple_robot_leg_01.svg)

The leg of the robot, on **standard Maya nodes** like `simple_robot_arm_02`
and with the same IK: a rig built with it and saved without its guide asks
for nothing but Maya.

What a leg has that an arm does not is a foot that has to stay where it is
put, on an ankle that is a hinge like everything else.

## The guide

A root and a row of locators, every one of them a hinge:

| locator | part |
| --- | --- |
| `root` | hip, the first hinge |
| `0_loc` | hip, the second hinge. The thigh starts here |
| `1_loc` | hip, the third hinge: the roll of the thigh |
| `2_loc` | the knee |
| `3_loc` | the ankle. The shin ends here, and the IK control goes here |
| `4_loc`, `5_loc` | what else the foot has: up to two more hinges, or none |

There is no locator for an end. An arm ends in a hand that turns freely; a
leg ends in the last hinge of its foot.

The build checks that the guide is a leg and says which of these it breaks:

- the second hinge is square to the first and to the third
- the third hinge turns around the thigh, the line from the second hinge to
  the knee
- the knee is square to the thigh and to the shin
- the hinges of the foot are square to each other

### Component settings

| setting | meaning |
| --- | --- |
| **Hinges** | one row per hinge, named by its part: the axis it turns around |
| **Match To Selected Joints** | snap the guide on a joint chain and take the free axis of every joint. Select **all** the joints, one per locator, in order: the skeleton of a leg has side branches, and which child is the leg cannot be guessed |
| **Folds Towards** | which way the knee folds. *Auto* reads it off the bend of the guide; a guide drawn straight needs the positive or the negative turn of the knee hinge picked |
| **The Knee Folds One Way Only** | the limit on the FK control of the knee. The IK never folds it back either way |
| **The Pole Vector Rides The IK Control** | on by default: turning the foot turns the knee with it. Off, the pole control stays with the body, at the knee |
| **The Foot Stays Put When The Hips Move** | on by default: the IK control sits under the global control of the rig and not under what the leg hangs off. Spaces listed in the IK Reference Array take over from it |
| **Default Fk/Ik Blend**, **Control Size**, **IK Reference Array** | as in the arm |

## The built rig

| control | channels | drives |
| --- | --- | --- |
| `fk<i>_ctl` | the one rotate axis of its hinge | that hinge |
| `ik_ctl` | `t` `r` | where the ankle goes, and how the foot is turned |
| `upv_ctl` | `t` | the pole vector, straight ahead of the ankle and riding the IK control |

Joints `0` ... `n-1`, one per hinge. One channel on the UI host, `blend`.

## What is added to the IK of the arm

**Checked passes.** The passes of the arm take care of the second hinge being
carried around by the first. They do not take care of a skeleton that is a
little off what a two bone chain takes it for, and on this leg the roll axis
of the thigh is a tenth of a degree off the line of the thigh - which left
the ankle 0.13 from the control. So what the passes find is put on a copy of
the hinges, the ankle of the copy is measured against the control, and
another pass aims past the control by what was missing. Twice over: 0.13
comes down to 0.027, then to about 0.001.

**The foot.** A foot on the ground has to stay as the IK control has it while
the leg moves above it. So the hinges of the foot are driven as well, by
what is left between where the shin has got to and where the control wants
the foot. With an ankle and one more hinge that is pitch and roll.

What two hinges cannot do is turn the foot about the shin. The leg does that
instead: the pole vector control rides the IK control and sits **straight
ahead of the ankle**, so the plane the leg folds in always has the way the
foot points in it. Turn the control and the knee comes round with the foot,
the way a leg works, and pitch and roll are all the foot has left to do.

## Notes

- Verified on the leg of the robot: six hinges on `x, x, z, z, z, x`, the
  main chain of its skeleton, drawn straight. The rig joints land on the
  skeleton and the build pose reads zero on every hinge.
- Over 1500 steps of 0.2 under the hip the ankle is at most 0.022 from the IK
  control - about 0.001 in ordinary poses, the worst of it near full reach -
  no hinge shows any rotation off its own axis, the knee never leaves its
  limit and never moves more than 0.32 in a step.
- The foot stays within 0.8 degrees of the IK control all through that walk,
  and within 0.4 with the control pitched, rolled or both. A yaw of 30 on the
  control turns the knee by 29.99.
- With the pole first put in front of the knee instead of the ankle the same
  walk had the foot up to 35 degrees off the control, and the yaw of 30
  turned the knee by 25.7: in front of the knee is ahead and up, and the up
  in it tilts the plane as soon as the foot is moved to a side.
- Letting the leg out from 0.8 to 1.2 of its reach with the pole pulled to a
  side turns the axis of the knee 0.14 degrees at the most in one step.
- Hung off a hips control - a plain mGear `control_01` - with the hips moved
  and turned three ways: the ankle leaves its place by 0.002 at the most and
  the foot turns by 0.26 degrees, while the hip joint goes with the hips.
  With the setting off the ankle goes 16 units along with them.
- **No plug-in.** The rig scene saved without the guide has one `requires`
  line, for Maya itself. The guide, like every Shifter guide, does use a node
  of the mGear plug-in: delete it before the rig is handed on.
- The knee of this skeleton folds towards the negative turn of its hinge, the
  shin swinging back. The template has that set; a leg that folds the other
  way has it one click away.
- Side branches of a skeleton are no part of the component. Their joints are
  children of the ones the rig drives and go where those go.
- Both sides build from the standard mGear mirror.
- Not built: a foot roll (heel, toe, bank) - the control sits on the ankle
  and turns the foot about it - limits on the hinges other than the knee, and
  an IK/FK match. The settings window was not opened in a live Maya.
