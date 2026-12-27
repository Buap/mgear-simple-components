# simple_lips_01

[Example guide](../guides/simple_lips_01.sgt) · [All components](../README.md)

![Control curves and joints for simple_lips_01](views/simple_lips_01.svg)

## The guide

Nine locators: the mouth center plus the eight rim points.

| locator | meaning |
| --- | --- |
| `root` | mouth center, only used to build the module frame |
| `upper` / `lower` | the lip centers, they get a main control |
| `cornerL` / `cornerR` | the mouth corners, they get a main control |
| `upperL`, `upperR`, `lowerL`, `lowerR` | the in between points |

The module frame is built from the locator positions: +X to the character
left (`cornerL` - `cornerR`), +Y up (`upper` - `lower`), +Z out of the mouth.

### Component settings

| setting | meaning |
| --- | --- |
| **Mouth Module Reference** | guide root of the `mouth_01` or `mouth_02` component. Select it in the viewport and press *Set From Selection*. Leave it empty to build without the follow. |
| **Corner Bias** | how much an in between control listens to the corner instead of the upper/lower control. `0.5` reproduces the sample rig, `0` = only the upper/lower control, `1` = only the corner. |
| **Control Size** | control icon scale |
| **Use Locator Orientation** | On by default: every rim control (corners, in between points, upper / lower) inherits the orientation of its own guide locator, so the controls wrap around the face. The `mouth` control always stays on the guide root frame (forward). Turn off to force every rim control flat to the module frame instead. |
| **Upper / Lower Lip, Corners Follow Jaw** | default values of the follow animation channels |

## The built rig

Thirteen controls and eight joints, same as the sample.

| control | drives |
| --- | --- |
| `mouth_ctl` | the whole module |
| `upper_ctl`, `lower_ctl` | the lip center **and** the two in between points next to it |
| `cornerL_ctl`, `cornerR_ctl` | the corner **and** the two in between points next to it |
| `upper_tweak_ctl`, `lower_tweak_ctl`, `cornerL_tweak_ctl`, `cornerR_tweak_ctl` | only their own joint |
| `upperL_ctl`, `upperR_ctl`, `lowerL_ctl`, `lowerR_ctl` | only their own joint |

Each in between control is parent constrained between a target under the
upper/lower control and a target under the corner control, so with the
default bias moving a main control by 1 moves its neighbours by 0.5 — the
sample rig's behaviour, verified number for number.

### Animation channels (on the UI host)

| channel | range | meaning |
| --- | --- | --- |
| `upperFollow` | 0 - 1 | how much the whole upper lip section follows the mouth module's `lipup_ctl` |
| `lowerFollow` | 0 - 1 | same for the lower lip section and `liplow_ctl` |
| `cornerFollow` | 0 - 1 | the corners blend between the two. `0` = the corners stay with the upper lip and do **not** drop when the jaw opens, `1` = they ride the lower lip all the way down. |

The four in between controls are not followed directly: their constraint
targets live inside the followed groups, so they inherit a blend of the
upper lip, the lower lip and the corners automatically.

## Follow implementation

The follow reads the world space delta of `lipup_ctl` / `liplow_ctl` since
the build pose and re-applies it to the lip sections as
`parentMatrix * delta * parentInverseMatrix`. That keeps `mouth_ctl` fully
working on top of the follow — verified: with the jaw open, moving
`mouth_ctl` still moves the joints by exactly the amount you dial in.

Both `mouth_01` and `mouth_02` expose `lipup_ctl` and `liplow_ctl`, so either
can be referenced.

## Notes

- Unlike the sample, the right side controls are **not** mirrored with a
  negative scale. All controls share the module frame, so `+tx` moves any
  control toward the character's left. This keeps the output joints clean
  (determinant `+1`, no negative scale — the sample's right side joints end
  up with `scale (1, 1, -1)`). The `invTx` / `invRy` / `invRz` mirror channels
  are set on the right controls so mGear's mirror/flip pose tools know what
  to negate.
- `icon.diamond` in mGear 4.2.7 raises `'tuple' object has no attribute 'x'`
  when a rotation offset is passed to it (one of its points is a plain tuple
  instead of a `Vector`). The corner controls work around it by not passing
  one.
