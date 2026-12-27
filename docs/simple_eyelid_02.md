# simple_eyelid_02

[Example guide](../guides/simple_eyelid_02.sgt) · [All components](../README.md)

![Control curves and joints for simple_eyelid_02](views/simple_eyelid_02.svg)

Next version of `simple_eyelid_01`. Same guide, same eyelid rig, plus one
new control: **`eye_ctl`**, a circle built on the module root (the eyeball
center, where the `eyelid_C0_root` guide locator sits).

That control moves and scales the **whole eye**:

- everything this module builds - the four eyelid controls and their joints
  hang under it,
- and the eyeball built by the `eye_01` component named in *Eye Look
  Reference*, so the eyeball, its `Over_ctl` / `fk_ctl` / `ik_ctl` and its
  joints ride along.

By default only the translate and the scale channels are keyable. The
control keeps the module frame (+Z out of the eye), so `+tx` always moves
the eye to the character's left, on both sides.

## New settings

| setting | meaning |
| --- | --- |
| **Eye Control Size** | size of the circle, relative to the eyeball radius read from the guide locators. `1.0` draws it 1.2 radius out, a ring around the eye. |
| **Drive the referenced eye module** | on by default. Off keeps the control local to the eyelids and leaves the referenced eye module alone. |
| **Rotation channels** | off by default. On makes the rotate channels of the eye control keyable too, so the whole eye can be tilted in its socket. |

Everything else - the locators, the maximum opening angles, the anim
channels, the look direction follow - works exactly as in
`simple_eyelid_01`.

## How the eye module is attached

The eye component is **not** reparented. Its component root is driven by
the world delta of `eye_ctl` since the build pose,
`restEye * restCtl^-1 * ctl.worldMatrix`, brought back into the local space
of that root with its `parentInverseMatrix`. Consequences:

- Anything the two modules have in common cancels out. With both parented
  under the head, moving the head leaves the eye root local transform
  untouched: the eye follows the head once, not twice.
- The look at target (`ik_cns`) is a child of the eye root, so it travels
  with the eye and the eyeball keeps looking where it looked. Unless an
  `ikrefarray` space is set on the eye component, in which case that space
  wins, as it should.
- The connection is made in the component's `finalize`, the last build
  step. Earlier would fight with the Connect step: parenting a component
  root preserves its world position, which means writing on the very
  channels this drive connects.

If the eye root is already locked or driven by something else, the drive is
skipped with a warning and the rest of the rig still builds.

## Notes

- The eyelid rig is scale correct: the control translation to lid rotation
  ratio is a local space ratio, so `moveSpeed` and the blink behave the same
  at any scale of the eye control.
- Child components connected to the eyelid guide root now parent to
  `eye_ctl` (`relatives["root"]`), not to the upper lid control.
