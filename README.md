# Simple Components for mGear Shifter

[По-русски](README.ru.md) · [Download ZIP](https://github.com/Buap/mgear-simple-components/archive/refs/heads/main.zip) · [Guide templates](guides/)

14 custom rigging components for Autodesk Maya and [mGear Shifter](https://github.com/mgear-dev/mgear). Each component comes with an editable guide template, a settings panel and illustrated documentation.

![Control curves and joints from the wing, jaw and wheel examples](docs/views/overview.svg)

## Build your first rig

1. Install [mGear 4.3.0](https://github.com/mgear-dev/mgear/releases/tag/4.3.0) and PyMEL for your version of Maya. Extract the ZIP or clone this repository.
2. In `Documents\maya\2024\Maya.env`, point Shifter to the extracted **components** folder. Adjust the example path to your installation.

```ini
MGEAR_SHIFTER_COMPONENT_PATH = C:\rigging\mgear-simple-components\components
```

3. If the variable already exists, append the folder to the same line with a semicolon on Windows. Restart Maya and look for `simple_` in **mGear → Shifter → Guide Manager**.
4. In an empty scene choose **mGear → Shifter → Build From Guide Template File** and select [guides/simple_wheel_01.sgt](guides/simple_wheel_01.sgt). You should see two wheels. Move a ground control forward over several frames and play the animation to see the roll.

To adjust placement before building, choose **Import Guide Template**, edit the locators, select the guide model and choose **Build from Selection**.

## Component catalog

Select a component name for its controls and settings. Each diagram shows the control curves and joint positions of one instance from the example.

### Face and head

| Component | Features | Guide |
| --- | --- | --- |
| [`simple_eyebrows_01`](docs/simple_eyebrows_01.md) | Both brows, mirrored guide placement and an independent center control | [`.sgt`](guides/simple_eyebrows_01.sgt) |
| [`simple_eyelid_01`](docs/simple_eyelid_01.md) | Blink, lid travel limits and gaze follow, paired with two `eye_01` guides | [`.sgt`](guides/simple_eyelid_01.sgt) |
| [`simple_eyelid_02`](docs/simple_eyelid_02.md) | A master control for moving and scaling an eye and its lids | [`.sgt`](guides/simple_eyelid_02.sgt) |
| [`simple_lips_01`](docs/simple_lips_01.md) | Eight lip points driven by an external `mouth_01` in the example | [`.sgt`](guides/simple_lips_01.sgt) |
| [`simple_jaw_lips_01`](docs/simple_jaw_lips_01.md) | Jaw, teeth and lip controls in one guide | [`.sgt`](guides/simple_jaw_lips_01.sgt) |
| [`simple_head_01`](docs/simple_head_01.md) | Head orientation switching between neck, body and world | [`.sgt`](guides/simple_head_01.sgt) |
| [`simple_neck_head_01`](docs/simple_neck_head_01.md) | Neck bias, intermediate FK controls and distributed twist | [`.sgt`](guides/simple_neck_head_01.sgt) |

### Wings and deformation

| Component | Features | Guide |
| --- | --- | --- |
| [`simple_wing_01`](docs/simple_wing_01.md) | IK/FK wings with adjustable feather counts, bend, sweep and twist | [`.sgt`](guides/simple_wing_01.sgt) |
| [`simple_ribbon_01`](docs/simple_ribbon_01.md) | NURBS ribbon with Bézier handles and volume preservation | [`.sgt`](guides/simple_ribbon_01.sgt) |

### Mechanics

| Component | Features | Guide |
| --- | --- | --- |
| [`simple_wheel_01`](docs/simple_wheel_01.md) | Ground contact, automatic roll, steering and manual spin | [`.sgt`](guides/simple_wheel_01.sgt) |
| [`simple_knuckle_boom_01`](docs/simple_knuckle_boom_01.md) | Three folding arms driven by one IK target | [`.sgt`](guides/simple_knuckle_boom_01.sgt) |
| [`simple_robot_arm_02`](docs/simple_robot_arm_02.md) | Robot arm with single-axis hinges and native Maya IK | [`.sgt`](guides/simple_robot_arm_02.sgt) |
| [`simple_robot_arm_01`](docs/simple_robot_arm_01.md) | Variable hinge chain with the experimental `simpleHingeIk` plug-in | [`.sgt`](guides/simple_robot_arm_01.sgt) |
| [`simple_robot_leg_01`](docs/simple_robot_leg_01.md) | Hinged leg with foot placement controlled by IK | [`.sgt`](guides/simple_robot_leg_01.sgt) |

## Dependencies and compatibility

Keep `simple_lips_01` installed alongside `simple_jaw_lips_01`. The latter imports the lip rig and guide helpers. The eyelid and lip examples also use stock Shifter components.

> [!WARNING]
> **Robot arms** — Start with [simple_robot_arm_02](docs/simple_robot_arm_02.md) for native Maya IK. Building `simple_robot_arm_01` loads the bundled Python plug-in. Its internal node ID can conflict with other plug-ins. Read the [solver notes](docs/simple_robot_arm_01.md#the-solver-plug-in) before building or sharing scenes.

All 14 templates were built on Windows with Maya 2024, PyMEL and mGear 4.3.0. A local build of mGear 4.2.7 also passed. Other versions, including mGear 5, are unverified.

## Verify the examples

With mGear and its solvers available to Maya, run the following from the repository root in PowerShell.

```powershell
& "C:\Program Files\Autodesk\Maya2024\bin\mayapy.exe" tests/smoke.py
```

[The test](tests/smoke.py) builds each template in a fresh standalone scene, checks the component source, controls, joints and dependency cycles, and moves the eyebrow center control. It loads the bundled arm solver. It does not open the settings panels. Set `MGEAR_SCRIPTS` to the folder containing the `mgear` Python package if using a separate installation.

## Credits and license

[MIT](LICENSE) © 2026 Buap. This independent collection includes code adapted from mGear, including the `mouth_01` jaw setup. See the [mGear MIT notice](docs/mgear-LICENSE.txt). The neck and head reference the behavior of an Advanced Skeleton rig. No source scenes are included.
