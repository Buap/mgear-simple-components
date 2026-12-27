# simple_jaw_lips_01

[Example guide](../guides/simple_jaw_lips_01.sgt) · [All components](../README.md)

![Control curves and joints for simple_jaw_lips_01](views/simple_jaw_lips_01.svg)

This combines the jaw and teeth from mGear's `mouth_01` with the eight lip points from [simple_lips_01](simple_lips_01.md). Keep both custom component folders together. The jaw component imports the lip component at build time.

| Locator | Placement |
| --- | --- |
| `jawpivot` | Hinge around which the jaw opens |
| `jaw` | Jaw control position |
| `rotcenter` | Pivot for mouth twist and the arc of the move control |
| `teethup`, `teethlow` | Upper and lower teeth controls |
| Lip rim | Upper and lower centers, both corners and the four intermediate points |

Place one side of the rim and mirror it in **Component Settings**. After building, open the jaw and check the upper lip, lower lip and corners. Adjust `upperFollow`, `lowerFollow` and `cornerFollow` to tune how much each region follows. The component uses its own jaw groups, so no external mouth reference is required.
