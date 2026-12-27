# simple_eyebrows_01

[Example guide](../guides/simple_eyebrows_01.sgt) · [All components](../README.md)

![Control curves and joints for simple_eyebrows_01](views/simple_eyebrows_01.svg)

Place the root on the face centerline. On one side, place the inner, middle and outer points, then place the two shift points between them. Use the mirror buttons in **Component Settings** to copy that side across the root's YZ plane.

Each brow has a master control. Moving the inner, middle or outer control also moves its neighboring shift controls. Adjust `shiftBias` to change the weight of the two targets. With `useLocatorOrientation` enabled, local Z follows the orientation of each locator. Aim Z away from the face to get a useful push direction.

The center control sits halfway between the two inner points. Move one inner control up by one unit and the center follows by half a unit. Move `center_ctl` to add an independent offset to the bridge joint.
