# simple_ribbon_01

[Example guide](../guides/simple_ribbon_01.sgt) · [All components](../README.md)

![Control curves and joints for simple_ribbon_01](views/simple_ribbon_01.svg)

Shifter rebuild of the ribbon module of the reference rig: a nurbs ribbon
stretched between two controls, with a row of joints riding its surface, a
bezier layer to shape it by hand, and volume preservation that squashes the
joints when it is pulled.

Everything the reference module has is a setting here, so the same component
builds a two control strip with three joints on it or a long spline with a
dozen. It is also the piece `simple_wing_01` left out: the bendy segments of
the wing are ribbons of exactly this kind.

## The guide

| element | meaning |
| --- | --- |
| `root` | the base of the ribbon |
| `tip` | the far end. The distance between the two is the length of the surface |
| `blade` | which way the ribbon faces. Its normal is the `+Z` of the joints riding the surface |

The mid controls are not guide locators: they are spread evenly between the
root and the tip, the way the reference module puts its single one in the
middle. A display curve runs from the root to the tip while the guide is
being placed.

## Component settings

| setting | meaning |
| --- | --- |
| **Driven Joints** | how many joints ride the surface. They sit at `u = (i + 0.5) / n`, so they are spread evenly with a half step at each end, and they are what gets skinned |
| **Mid Controls** | controls between the root and the tip. Each one gets a driver joint that skins the surface, and a bezier anchor of its own. `0` builds a plain two control strip |
| **Surface Spans** | spans of the nurbs surface along its length. `0` uses one per driver control, which is the least the skin needs; more makes a smoother bend |
| **Width** | width of the surface, in guide size units. It also sets how big the controls are drawn. It has no effect on the rig: the joints ride the centre line |
| **Build The Bezier Layer** | off builds the ribbon with the driver controls alone |
| **Control Offset** | how far off the ribbon the bezier controls are drawn, in ribbon widths, so they do not sit inside the surface |
| **Auto / Manual / Gradual Volume**, **Gradual Intensity**, **Gradual Spread** | starting values of the animation channels below |
| **Control Size** | icon size |

## The built rig

| control | drives |
| --- | --- |
| `root_ctl` | the base, and the whole module with it |
| `mid<i>_ctl` | bends the ribbon between the ends |
| `tip_ctl` | the far end. Pulling it away stretches the surface |
| `bezier<i>_ctl` | a bezier anchor, on every mid control |
| `bezier<i>_tanIn_ctl`, `bezier<i>_tanOut_ctl` | the tangent handles either side of an anchor. The root has an out handle only, the tip an in handle only |

Joints: `root`, `div0` .. `divN`, `tip`. The driver joints that skin the
surface are internal to the component and are not part of the deform
skeleton, the same way the reference rig leaves its middle driver unskinned.

The frame of a driven joint is `+Y` along the ribbon, `+Z` its normal and
`+X` across the width, which is the frame the driver controls are built on:
a rotation on a driver turns the joints the same way round.

### Animation channels (on the UI host)

| channel | meaning |
| --- | --- |
| `autoVolume` | `0` no automatic squash, `1` full: the joints scale by `restLength / arcLength` across the ribbon |
| `manualVolume` | added to 1 and multiplied in, squash by hand |
| `gradualVolume` | `0` every joint squashes the same, `1` the middle of the ribbon takes it and the ends stay put |
| `gradualIntensity` | how deep the middle goes |
| `gradualSpread` | where along the falloff the deepest point sits |
| `midCtlVis`, `bezierCtlVis` | show and hide the two control layers |

## How the layers stack

```
driver controls  ->  driver joints  ->  skinCluster on the ribbon surface

bezier curve     ->  clusters  ->  wire on a copy of the surface
                        ->  blend shape into the surface, BEFORE the skin

driven joints    <-  pointOnSurfaceInfo at u, built into a matrix
```

The bezier layer writes into the ribbon in its rest space, so the bend is
stored on the surface itself and the skin then carries it wherever the driver
controls take the module. Push a bezier handle, turn the root control, and
the bend turns with it instead of staying behind in world space.

The whole deformed side of the module sits in a group with
`inheritsTransform` off. The driver joints already carry the module wherever
it goes, so a surface that moved with the component as well would be
transformed twice. That is the trick the reference rig uses, and it is why
the ribbon can be skinned to joints that live in the same hierarchy.

## Notes

- Built next to the reference rig in a live Maya and compared by the numbers.
  The driven joints land on the same positions to `0.00000`, at rest and with
  a mid control pushed 6 units sideways, and the surface points come out on
  the same spread. Manual volume matches exactly; automatic volume and the
  whole gradual family match to the fourth decimal.
- That last difference is the reference rig's own: its two module scale
  locators are `1.0003` apart instead of `1`, so its rest scale is `1.0003`
  and not `1`.
- The reference rig builds the frame of a driven joint out of one cross
  product and gets a left handed matrix: its `+Z` is the negated surface
  normal and the decomposed scale is `1, 1, -1`. It gets away with it because
  only translate and rotate are connected. Here the second axis is crossed as
  well, so the frame is right handed and the same rotations come out of it.
- Gradual volume maps the middle of the ribbon to the **middle** of its remap
  curve, not the end. Past the knot the curve is a straight run into
  `volume ** 2` and nothing the animator dials would move it, so the deepest
  joint would stop answering to intensity and spread. The reference rig maps
  its joints the same way.
- Both sides build from the standard mGear mirror (`Duplicate Symmetry`).
  The ribbon frame is built without `negate`, unlike a limb: the surface is
  real geometry and has to run from the root to the tip on both sides. The
  controls declare `tz`, `rx` and `ry` as their mirrored channels, which is
  what that frame works out to. Verified: mirrored positions to `0.00000`,
  and a pose mirrors on those channels to `0.00000`.
- The driver controls are siblings, so every end of the ribbon is driven on
  its own: pushing the root bends its end and leaves the far one exactly
  where it was. The whole module is moved by the component it is parented to.
  In the reference rig the tip control is nested under the root one, but its
  group is driven by a matrix that cancels the parent out, which comes to the
  same thing. Verified against it in a live scene: pushing the root, the mid
  or the tip control moves the driven joints by the same amounts on both
  rigs, to `0.000000`, and the far control stays put on both.
- Not rebuilt: the space switch that lets the reference module hang each end
  off another module's output. Parenting the whole component is the only hook
  here.
