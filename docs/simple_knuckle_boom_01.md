# simple_knuckle_boom_01

[Example guide](../guides/simple_knuckle_boom_01.sgt) · [All components](../README.md)

![Control curves and joints for simple_knuckle_boom_01](views/simple_knuckle_boom_01.svg)

The folding boom of a knuckle lift: three arms with a knuckle between each
pair, driven by one IK control at the end of the last arm.

## The guide

Six locators, one per hinge pin, each hanging under the one before:

| locator | what it is |
| --- | --- |
| `root` | the pin of the first arm, on the turntable |
| `knee0` | the far pin of the first arm, where the first knuckle hangs |
| `arm1` | the pin of the second arm, on the first knuckle |
| `knee1` | the far pin of the second arm, the second knuckle |
| `arm2` | the pin of the third arm, on the second knuckle |
| `end` | the point on the third arm the IK control pulls |

The orientation of the guide root is the rest orientation of every segment.

### Component settings

- **Knuckles Ride On The Arm Below** (`lockKnuckles`, on) — the knuckle
  joints of the IK chain have their rotation locked, as in the reference
  rig: only the upper pin of each knuckle turns. Off, the single chain
  solver shares each turn evenly between both pins of the knuckle.
- **IK Control Under The Global Control** (`ikGlobal`, on) — the IK control
  is moved under the global control of the rig, so a turntable that turns
  towards it does not turn it too.
- **IK Control Turns Around The Turntable** (`yawPivot`, on) — opens `ry`
  on the IK control. Turning it swings the control round the vertical
  through `root` (a group on that axis turns, `ik_cns` turns back around the
  control), so the control turns once and keeps its pivot on itself; a
  turntable that aims at it turns the same amount.
- **Control Size** (`ctlSize`).

## The built rig

- `ik_ctl` — the cube at `end`: translation, and `ry` around the turntable
  axis when `yawPivot` is on.
- `seg0` … `seg4` — one transform per arm and knuckle, on its pin; joints
  `0` … `4` follow them. Guide children of a locator hang off its segment
  (`end` belongs to `seg4`).
- A hidden joint chain on the six pins with one `ikSCsolver` handle. The
  handle rides `ikGoal`, not the control: the control's height and its
  distance from the vertical through `root`, put straight ahead in the plane
  of the boom. Those do not change as the turntable turns, so the boom stays
  in its plane whichever is evaluated first.

## How the boom unfolds

Exactly as in the reference lift rig: one single chain IK over all six pins,
the knuckle joints locked. The single chain solver shares the turn between
the three arms, a little on the first and more on the second and the third,
and each knuckle stays fixed on the arm below it. It reaches everywhere and
moves smoothly; nothing limits it, so pulled far enough the arms pass through
each other or the ground.

## Notes

- `ikSpringSolver` cannot solve this chain: it folds as a zigzag, with the
  bends going opposite ways, and the spring solver only handles chains that
  all bend one way. `ikRPsolver` reaches but twists the arms into wild poses.
- The knuckles have to be joints of the chain. Without them the same single
  chain solver crosses the second arm through the first in most poses.
- The chain is drawn and oriented the way Maya does it (`orientJoint xyz`,
  `secondaryAxisOrient yup`). The single chain solver over a folded zigzag is
  sensitive to that: a hinge kept on one fixed axis, or the joints limited to
  the hinge axis by their degrees of freedom, leave it turning the chain as a
  stick, and a wrong joint orient let it drift out of its plane.
- No limits, no space switch for the IK control, no FK on the arms.
