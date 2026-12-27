# simple_eyelid_01

[Example guide](../guides/simple_eyelid_01.sgt) · [All components](../README.md)

![Control curves and joints for simple_eyelid_01](views/simple_eyelid_01.svg)

## The guide

| locator | meaning |
| --- | --- |
| `root`  | center of the eyeball. Every eyelid rotation happens around it. |
| `upper` | rest position of the upper lid, on the eyeball surface |
| `lower` | rest position of the lower lid |
| `inner` | inner corner |
| `outer` | outer corner |

The distance from `root` to a locator is the radius of the sphere that lid
slides on, so each lid can have its own radius.

### Maximum opening angle

**Rotate the `upper` / `lower` locator (rotateX) to set how far that lid can
open.** The rotation is read as a rotation around the module center, and a
red marker with a display curve shows live where the lid ends up when fully
open. The default guide ships with -22 degrees on the upper lid and +14 on
the lower one.

Only the opening direction is limited. Closing is free, which is what the
blink needs.

### Component settings

| setting | meaning |
| --- | --- |
| **Eye Look Reference** | guide root of the `eye_01` component that drives the look direction. Select it in the viewport and press *Set From Selection*. Leave it empty to build without the follow. |
| **Move Speed** | control translation to lid rotation ratio. `1.0` means the control stays under the cursor: dragging it one unit slides it one unit along the eyeball surface. Raise it to make the lids more sensitive. |
| **Blink Height** | default value of the `blinkHeight` animation channel |
| **Control Size** | control icon scale |
| **Upper / Lower / Inner / Outer Lid** | default value of the per control `follow` channels |
| **Vertical / Horizontal Multiplier** | static weighting of the follow, applied to the up/down and left/right parts of the look direction |

## The built rig

Four controls and four joints per eye.

| control | channels | drives |
| --- | --- | --- |
| `upper_ctl`, `lower_ctl` | `tx` `ty` `rz` | `tx`/`ty` rotate the lid around the eye center, `rz` twists the joint |
| `inner_ctl`, `outer_ctl` | `t` `r` | the corner joint directly |

The lid controls ride the eyeball: their group is driven by the resulting
position on the sphere, and an inverse group cancels the control's own
translation, so the icon stays glued to the surface.

### Animation channels (on the UI host)

| channel | range | meaning |
| --- | --- | --- |
| `blink` | 0 - 1 | closes the eye. The upper lid comes down, the lower one comes up, and at `1` they meet exactly on the same point. |
| `blinkHeight` | 0 - 1 | where they meet. `0` = at the upper lid rest position, `1` = at the lower lid rest position, `0.5` = halfway. |
| `moveSpeed` | | live version of the guide setting |
| `upperFollow`, `lowerFollow`, `innerFollow`, `outerFollow` | 0 - 1 | how much each control follows the eye look direction. `1` = the control rotates as much as the eye. Lids usually want more than the corners. |

`blink` blends against the control offset, so at `blink = 1` the lids always
meet, whatever the controls are doing.

By default the channels land on the rig UI host (the global control). Set
*Channels Host Settings > Host* in the component main settings to put them on
a face UI control instead.

## Look direction follow

`eyeRef` must name a guide of an `eye_01` component, for example
`eye_L0_root`. At build time the component resolves it to that component's
`fk_ctl` and reads its rotation relative to the eye component root, so the
follow reacts to the `ik_ctl` aim, the `fk_ctl` and the `Over_ctl` together,
and is not disturbed by head motion.

The follow rotation is applied between the lid rest frame and the control
driven rotation, so it is limited by the maximum opening angle just like the
control is — the lid cannot be pushed past its limit by the eye.

Place the eyelid module root on the same spot as the eye module root. The
component builds its own frame from the locator positions (+Z out of the eye,
+Y up), so the guide root rotation does not have to be exact, but the two
modules should look in roughly the same direction.

## Notes

- Both sides build from the standard mGear mirror (`Duplicate Symmetry`).
  The frames are not negated, mirroring of poses is handled by the
  `invTx` / `invRz` mirror channels on the controls, same as `eye_01`.
