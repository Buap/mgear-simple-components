# simple_head_01

[Example guide](../guides/simple_head_01.sgt) · [All components](../README.md)

![Control curves and joints for simple_head_01](views/simple_head_01.svg)

Use this component when a neck already exists. Parent the guide to the last neck guide, place `root` at the head pivot, `end` at the tip and `settings` where the animator can reach the small settings control.

The head follows its parent in position. The settings control changes the orientation space.

- Raise `world` to keep the head oriented to the rig's global space as the neck turns.
- Set `bodyRef` to a torso component's guide root to enable `bodyOrient`. Set `world` to zero to see the full effect of the body reference.

The example is a standalone head without a torso reference. For a combined neck and head with twist distribution, use [simple_neck_head_01](simple_neck_head_01.md).
