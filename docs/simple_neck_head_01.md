# simple_neck_head_01

[Example guide](../guides/simple_neck_head_01.sgt) · [All components](../README.md)

![Control curves and joints for simple_neck_head_01](views/simple_neck_head_01.svg)

A neck and head with shared rotation, bias, intermediate FK controls and
twist distribution. The control layout follows an Advanced Skeleton reference
rig. Use separate components for the eyes and jaw.

## The guide

| locator | what it is |
| --- | --- |
| `root` | the base of the neck (`Neck_M`) |
| `head` | the head joint (`Head_M`) |
| `end` | the tip of the head (`HeadEnd_M`) |

The Z of the guide root points forward. `division` neck joints are spread
evenly from `root` to `head`, as Advanced Skeleton spreads its neck parts.
The joints are oriented like the Advanced Skeleton ones: X runs down the
chain, Y points forward.

### Component settings

- **Neck Joints** (`division`, 3) — how many neck joints.
- **Advanced Skeleton Compatible** (`asCompatible`, on) — copies a quirk of
  the source rig, see below. Off, the neck shares its turn exactly.
- **Control Size** (`ctlSize`).
- **Bias**, **Global** (`biasDefault`, `globalDefault`) — default values of
  the channels.

## The built rig

| control | in the source rig | channels |
| --- | --- | --- |
| `neck_ctl` | `FKNeck_M` | all, `bias` (-10 … 10), `inbetweenVis` |
| `neck1_ctl` … | `FKNeckPart1_M` … | all, shown by `inbetweenVis` |
| `head_ctl` | `FKHead_M` | all, `Global` (0 … 10) |

All of them rotate in zyx, like the source controls. Joints: `0` … `N-1`
for the neck, then `head` and `end`.

## How it works

- **The neck turn is shared out.** Each neck joint takes a part of the turn
  of `neck_ctl`: a `blendMatrix` from the rest frame of the neck to the
  control, with a rotate weight off a `remapValue` on `bias`. At bias 0
  every joint gets 1/N, at -10 the base joint gets nothing and the rest
  share the turn, at 10 the base joint takes it all. Only the base joint
  takes the translation and the scale of the control.
- **Global** blends the orientation of the head from riding the neck to
  holding its rest orientation under the global control (Main). The
  position always stays with the neck.
- **Head twist down the neck.** The turn of the head control about its own
  X, seen from where the head sits on the neck (Global included), is read the
  swing-twist way, and neck joint i of N takes i/N of it about its own X.
  Advanced Skeleton does the same through the offset of the orient
  constraints on its deform joints.

## Notes

- **The quirk `asCompatible` copies.** In Advanced Skeleton the
  `decomposeMatrix` of every neck part past the first hands its rotation over
  as xyz angles to a node that rotates in zyx. A turn on one axis comes out
  right, a turn on several axes does not, and then the shares no longer add up
  to the whole turn of the neck control. On, the rig matches the source to the
  last digit, so animation from it plays the same. Off, the shares are exact,
  and the head always ends up turned by the whole turn of `neck_ctl`.
- Advanced Skeleton reads the twist angle with `quatToEuler`, a node from
  the quatNodes plug-in, which `mayapy` does not load. Here
  `composeMatrix` + `decomposeMatrix` do that job, so the rig is made of
  nodes Maya always has.
- The scale handling of the Advanced Skeleton neck (its `FKPS` scale
  constraints) is not copied: scaling `neck_ctl` scales the whole chain from
  the base.
- The reference setup was checked in ten poses. The guide settings window was also checked in Maya 2024.
