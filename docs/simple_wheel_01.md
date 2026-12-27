# simple_wheel_01

[Example guide](../guides/simple_wheel_01.sgt) · [All components](../README.md)

![Control curves and joints for simple_wheel_01](views/simple_wheel_01.svg)

Shifter rebuild of the wheel module of the reference rig: a wheel that rolls
itself when it is driven along the ground, steers, and can be spun by hand.

The wheel is placed by its **contact point**, not by its hub: that is the part
that has to sit on the road, and the hub rides a radius above it. Neither of
the two main controls turns the wheel on its own axle — `rx` is locked on both,
the way the reference rig locks it. The wheel turns from the ground it covers
and from the Manual Spin channel, so it never drifts out of contact by hand.

## The guide

| locator | meaning |
| --- | --- |
| `root` | the hub, the centre of the wheel. The joint goes here |
| `bottom` | where the wheel touches the ground. Its distance from the root is the radius the roll is computed from, and it is where the main control is drawn |
| `direction` | which way the wheel rolls forward. Only the direction matters, not how far away the locator is |

The three of them build the frame the module runs on: `+Y` up, `+Z` forward,
`+X` the axle, and a positive turn on that axle rolls the wheel forward. A
wheel leaning over and rolling off at an angle works the same way — nothing
here assumes a world axis.

## Component settings

| setting | meaning |
| --- | --- |
| **Auto Roll** | starting value of the channel. `1` rolls the wheel from the ground it covers, `0` leaves it to the manual spin |
| **Build The Tweak Controls** | a small control on top of each of the two main ones, hidden until the Tweak Controls channel is turned on |
| **Control Size** | icon size |

The radius is not a setting: it is the distance between the root and the bottom
locator, so a wheel is resized by moving them.

## The built rig

| control | drives |
| --- | --- |
| `bottom_ctl` | the contact point, and the wheel with it. This is what you drive along the road |
| `bottomTweak_ctl` | a small offset on top of it |
| `center_ctl` | the hub, one radius above the contact |
| `centerTweak_ctl` | a small offset on top of that |

One joint, at the hub.

### Animation channels (on the UI host)

| channel | meaning |
| --- | --- |
| `steer` | turns the wheel around its up axis. The direction the roll counts ground along turns with it |
| `manualSpin` | turns the wheel on its axle by hand, on top of whatever it rolled |
| `autoRoll` | `1` rolls from the ground covered, `0` off |
| `brake` | `1` holds the wheel while it keeps moving, and anything between drags it |
| `resetRoll` | wipes the roll that has piled up and holds it at zero while it is on |

## How the roll works

Two groups keep the world position of the hub, one for this frame and one for
the frame before. The distance between them, projected on the way the wheel
points, is the ground it covered::

    motion = current - previous
    travel = dot(motion, forward) * length(motion)
    turn   = travel / (2 pi radius * moduleScale) * 360
           * autoRoll * (1 - brake) * (1 - resetRoll)

That is the roll of **one frame**. An expression adds it to a running total
once per frame change and copies the current position into the previous one:
a wheel has to remember how far it has already turned, and no node holds the
sum of every frame before this one.

Two things follow from that, and they are the same in the reference rig:

- **Scrubbing backwards adds to the total** instead of taking it away. Reset
  Roll is the way out.
- **Moving a control is moving a control**, whether it is animation or a
  cleanup: putting a wheel back where it started rolls it back. Hold Reset
  Roll while doing it.

The rig being carried along counts too: the two position groups sit in a group
with `inheritsTransform` off, so they read world positions. Drive the whole car
forward and the wheels turn without anyone touching them.

## Notes

- Built next to the reference rig in a live Maya and driven by the same moves.
  Steering matches to four decimals, the manual spin matches exactly, and the
  roll of a single step agrees to the constant each rig uses.
- Those constants differ: the reference multiplies its radius by `6.283`, this
  one by `2 pi`. On a wheel of radius 19 a step of 5 units reads `15.0735` there
  and `15.0778` here, and `15.0778` is what the arithmetic says.
- Over six steps the reference reads `105.5146` where the ground covered is
  worth `90.4670`: it picks up exactly one extra step on the second frame of a
  move and carries it from then on, at the same rate as this one. The cause was
  not isolated; the difference in construction at that spot is that the
  reference drives its position reader with a `parentConstraint` where this
  component uses a matrix connection.
- The reference guards its motion vector against being zero by testing whether
  its three components add up to zero, which also fires on a real move like
  `(1, -1, 0)` and gives that frame a wrong roll. The length is the thing that
  is actually zero, so this one tests that.
- The reset channel is named directly inside the expression instead of being
  read with `getAttr`, which is what makes flipping it take effect at once
  rather than on the next frame change. Everything else in there is read with
  `getAttr` on purpose: the running total is a plug the expression writes, and
  naming it would be a cycle.
- Both sides build from the standard mGear mirror (`Duplicate Symmetry`) and
  roll the same way round, which is what a car needs. Verified: identical
  frames, identical roll to `0.0001`, and a pose mirrors on `tx`, `ry` and `rz`.
