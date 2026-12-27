# simple_wing_01

[Example guide](../guides/simple_wing_01.sgt) · [All components](../README.md)

![Control curves and joints for simple_wing_01](views/simple_wing_01.svg)

Shifter rebuild of the wing rig: the IK/FK wing chain and the feather system.
How many feathers each section gets is asked when the component is created
and can be changed later in the settings, so the same module builds a five
feather stub or a forty feather eagle wing.

Every feather is drawn as its own guide locator, so its base, the direction
it points at and its roll are placed by hand like any other guide element.
A feather is a chain of bones, and three channels on each aim control curl
those chains: bend, sweep and twist.

Not rebuilt from the reference rig (yet): the two bendy ribbon segments with
their bezier controls, the volume preservation and the soft IK. The chain
below uses mGear's own `gear_ikfk2Bone` solver, which already carries stretch,
slide, softness and roll, so those are the natural place to hang the ribbons
on later.

## The guide

| locator | meaning |
| --- | --- |
| `root` | the wing base, on the body. Gets `base_ctl`, the clavicle of the wing |
| `shoulder` | root of the IK/FK chain |
| `elbow` | the bend |
| `wrist` | end of the two bone chain |
| `hand` | the metacarpals, the tip of the wing bones |
| `aimA` .. `aimD` | the feather axis of the shoulder, elbow, wrist and hand |
| `scapulaFeather0` .. `N` | one locator per scapula feather |
| `secondaryFeather0` .. `N` | one locator per secondary feather |
| `primaryFeather0` .. `N` | one locator per primary feather |

The aim locators set the default. The **direction** from a station to its aim
locator is the way the feathers of that station point, and the **distance**
is the feather length used to size the control icons. A display curve is
drawn from every station to its aim locator, so the fan is readable while
placing the guide.

The feather locators are the per feather override, drawn green with a line
along their own +Y:

| what you move | what it sets |
| --- | --- |
| position | the base of the feather. How far it projects along the section also sets `t`, and with it the point constraint weights and the default `blendToRoot` |
| +Y axis (rotate) | the direction the feather points at, and the axis its bones are laid out on |
| +X axis (roll around +Y) | the roll of the feather, and with it the orientation of its joints |
| scale on Y | the length of that feather: where its bones fall, and the size of its control icon |

The index is 0 based, so `scapulaFeather0` is the locator of the control and
the joint named `scapula_feather1`.

A feather may be dragged off the line between the two stations: the offset is
kept in the frame of the station at the body end of the section, so it rides
the bone when the wing bends, and the fan still turns around the base of the
feather.

The default layout is the reference rig's, scaled down to a standard guide
size: the feathers evenly spread on `t = i / (n + 1)`, pointing at the
interpolation of the two aim locators of their section.

## Component settings

| setting | meaning |
| --- | --- |
| **Scapula / Secondary / Primary Feathers** | how many feathers each section builds. `0` builds a section with no feathers. Changing a count adds or removes guide locators right away: the ones placed by hand stay where they are, the untouched ones are re-spread evenly |
| **Bones each** | how many bones one feather of that section is made of. `1` is a single joint, more makes it a chain that the aim channels can curl. The locator shows the bones as ticks along its axis |
| **Show the per bone controls** | on by default: every bone past the first gets a small ring control. Off builds the chains without them, driven only by the aim channels |
| **Distribute Feathers** | put every feather locator back on the default layout, hand placed ones included |
| **Select Feather Locators** | select all of them, to move or rotate the set at once |
| **Follow The Section** | how much the base of a feather slides along its section when the wing bends or stretches. `1` spreads them between the two stations, `0` makes them rigid to their own station, the way the reference rig works |
| **Feather Control Size** | icon size, `1` draws a feather as long as the aim locator of its station |
| **Auto Orient Aim B** | default value of the channel that makes the elbow aim control average the two around it |
| **Default Fk/Ik Blend** | `0` = FK, `1` = IK, same way round as the standard mGear limbs |
| **Max Stretch**, **Control Size** | as in the mGear limbs |

## The built rig

| control | drives |
| --- | --- |
| `base_ctl` | the whole wing |
| `fk0_ctl`, `fk1_ctl`, `fk2_ctl` | the FK chain |
| `ik_ctl`, `upv_ctl` | the IK chain |
| `hand_ctl` | the metacarpals segment, in both FK and IK |
| `aimA_ctl` .. `aimD_ctl` | rotate to fan the feathers of the sections next to them, and carry the `bend` / `sweep` / `twist` channels that curl their chains |
| `<section>_feather<i>_ctl` | the base of one feather, its first bone |
| `<section>_feather<i>_seg<k>_ctl` | the bones after the first, one ring each |

Joints: `base`, `shoulder`, `elbow`, `wrist`, `hand`, then every feather with
all of its bones (`<section>_feather<i>`, `<section>_feather<i>_seg2` ...),
the first one parented under the joint of its own section and the rest
chained onto it.

### Animation channels

`blend`, `roll`, `ikscale`, `maxstretch`, `slide`, `softness`, `reverse` are
the standard `gear_ikfk2Bone` set. `autoOrient` sits next to them, every
feather control carries its own `blendToRoot`, and every aim control carries
`bend`, `sweep` and `twist`.

## The feather chains

A feather is a chain of bones along its own axis. Three channels on every aim
control curl the chains that listen to it:

| channel | what it does |
| --- | --- |
| **Bend Up / Down** | bends the feather towards the wing normal and back |
| **Sweep Side** | bends it sideways, in the plane of the wing |
| **Twist** | rolls it along its own axis |

A feather mixes the channels of the two aim controls of its section with its
`blendToRoot`, exactly the way it mixes their orientation, so the sections
meet without a jump. The result is shared evenly by the bones: the number in
the channel is the angle of the **tip** of the feather, and the chain bends
into an arc.

The channels drive groups above the controls, never the controls themselves,
so an animator can still pose a single feather by hand on top of them. A
positive `bend` lifts the feather on both wings and a positive `twist` rolls
it the same way round: both are negated on the mirrored side, where the
feather frames are mirrored too.

## How the feathers work

Three sections, each spanning two stations: scapula `A -> B`, secondary
`B -> C`, primary `C -> D`.

`t`, how far along its section a feather sits, is the projection of its guide
locator on the line between the two stations, and its fan weight is
`blendToRoot = 1 - t`. A locator nobody touched sits at `t = i / (n + 1)`,
which is the reference rig's layout: 5 feathers land on 1/6, 2/6 ... 5/6 with
exactly those weights, so any feather count reproduces the same falloff.

Drag a feather towards the elbow and it listens to the elbow that much more,
and slides that much further out when the wing stretches — the weights follow
the locator, they are not fixed per index.

Orientation is the deviation of the two aim controls of the section, blended
by `blendToRoot`:

- per station there is one group aim constrained at a target under that
  station's aim control, so its local rotation is *zero at the build pose*
  and reads as "how far that aim control has been turned", measured in the
  frame of the section;
- the group of the far station is point constrained to its aim control, so it
  measures a direction at the far end while still reporting in the near
  frame. That is what makes a section fan when the joint at its far end
  bends;
- the two rotations are blended with a `pairBlend` in quaternion mode, so a
  wide fold interpolates cleanly instead of going through euler.

The rest direction of a feather is the +Y of its own guide locator, which by
default is interpolated between the two aim locators of its section, so the
fan already sweeps at the build pose instead of every feather in a section
pointing the same way.

The stations are parent constrained to the solver outputs rather than
parented under them: the bone lengths live in the scale of those outputs, and
the feathers should travel with the wing, not be scaled by it.

## Notes

- Verified on a build with 7 / 4 / 6 feathers: positions land on `i/(n+1)`
  exactly, `blendToRoot` ramps exactly, every orient group is zero at the
  build pose, and the rig returns to the rest pose with no drift.
- A guide saved before the feather locators existed still builds: with no
  locator to read, every feather falls back to the even spread. Importing an
  old template, or pressing **Update Guide** on such a guide, draws the
  locators on that same layout.
- A guide saved before the bone counts existed keeps building one joint per
  feather, the way it did. Shifter marks it as out of date: press **Update
  Guide** and the settings appear, with 3 bones per feather as the new
  default.
- Rotating an aim control turns feather `i` by `angle * blendToRoot`, to the
  degree. With `autoOrient` on, turning `aimA` also drags `aimB` half way,
  which is the point of that channel.
- `orientConstraint` keeps **one** offset for all of its targets, so an auto
  orient built with `maintainOffset` tilts the rest pose as soon as the
  weights change. The rest orientation is carried by two driver groups
  instead, one under each neighbour control, the same trick the reference rig
  uses.
- Both sides build from the standard mGear mirror (`Duplicate Symmetry`).
  Verified: mirrored positions, mirrored feather directions, no negative
  scale on the joints, and the fan reacts the same on both wings.
