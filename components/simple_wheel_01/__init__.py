"""Component Simple Wheel 01 module.

Shifter rebuild of the wheel module of the reference rig: a wheel that rolls
itself when it is driven along the ground, steers, and can be spun by hand.

The controls
------------
From the ground up::

    steer_npo            turns around the up axis, driven by the steer channel
      bottom_ctl         the ground contact, where the wheel is placed from
        bottomTweak_ctl  a small offset on top of it
          center_ctl     the hub, one radius above the contact
            centerTweak_ctl
              spin       manual spin, on the axle
                roll     what the wheel rolled this frame
                  rolled everything it has rolled so far -> the joint

The wheel is placed by its **contact point**, not by its hub: that is the
part that has to sit on the road, and the hub rides a radius above it. `rx`
is locked on both main controls, the way the reference rig locks it: the
wheel turns from `manualSpin` and from the roll, never by hand.

The auto roll
-------------
Two groups keep the world position of the hub, one for this frame and one
for the frame before. The distance between them, projected on the direction
the wheel points at, is how far the wheel travelled, and dividing that by the
circumference gives the turn::

    motion  = current - previous                       (world)
    travel  = dot(motion, forward) * length(motion)
    turn    = travel / (2 pi radius * moduleScale) * 360
            * autoRoll * (1 - brake) * (1 - reset)

`turn` is the roll of **one frame**. An expression adds it to a running total
once per frame change and copies the current position into the previous one,
which is the only way to accumulate: the wheel has to remember how far it has
already turned.

Scrubbing backwards adds to the total as well, the same way it does in the
reference rig. `reset` zeroes the total and holds it there while it is on.
"""

import math

import pymel.core as pm
from pymel.core import datatypes

from mgear.shifter import component

from mgear.core import (attribute, node, primitive, transform, vector)


# What the reference rig multiplies its radius by to get the circumference.
# Two pi, near enough: its own constant reads 6.283.
TAU = 2.0 * math.pi

# Channels the mirror tools have to negate. The wheel frame is built without
# `negate` so a mirrored wheel still points the way its guide points, so only
# the axis across the rig flips.
MIRROR_CHANNELS = ["tx", "ry", "rz"]


##########################################################
# COMPONENT
##########################################################


class Component(component.Main):
    """Shifter component Class"""

    # =====================================================
    # OBJECTS
    # =====================================================
    def addObjects(self):
        """Add all the objects needed to create the component."""

        self.ctl_size = self.size * self.settings["ctlSize"]
        self.use_tweaks = self.settings["tweakCtls"]
        self.tweak_ctl = []

        self.radius = vector.getDistance(self.guide.pos["root"],
                                         self.guide.pos["bottom"])
        if self.radius < 1e-5:
            pm.displayWarning(
                "%s: the bottom locator sits on the root one, so the wheel "
                "has no radius. Falling back on the guide size."
                % self.fullName)
            self.radius = self.size * 0.5

        # the frame of the wheel: +X the axle, +Y up, +Z the way it rolls
        self.frame = self._wheel_frame()
        self.axle = _matrix_axis(self.frame, 0)
        self.up = _matrix_axis(self.frame, 1)
        self.forward = _matrix_axis(self.frame, 2)

        self._add_controls()
        self._add_spin()
        self._add_position_readers()

    # -----------------------------------------------------
    def _wheel_frame(self):
        """The frame the whole module is built on.

        `+Y` is up, away from the ground contact, `+Z` is the way the guide
        says the wheel rolls, and `+X` is the axle it turns around. A
        positive turn on that axle rolls the wheel forward.
        """

        down = self.guide.pos["bottom"] - self.guide.pos["root"]
        up = -down.normal()

        forward = self.guide.pos["direction"] - self.guide.pos["root"]
        # only the part of it across the axle counts, so a direction locator
        # that was dragged up or down still reads as "this way"
        forward = forward - up * (forward * up)
        if forward.length() < 1e-5:
            forward = datatypes.Vector(0, 0, 1)
        forward = forward.normal()

        m = datatypes.Matrix()
        axle = up ^ forward
        for i, v in enumerate((axle, up, forward)):
            m[i] = [v[0], v[1], v[2], 0.0]
        m[3] = [self.guide.pos["root"][0], self.guide.pos["root"][1],
                self.guide.pos["root"][2], 1.0]

        return m

    # -----------------------------------------------------
    def _add_controls(self):
        """The contact control, the hub, and the tweaks on top of them."""

        self.ctl_grp = primitive.addTransform(
            self.root, self.getName("ctl_grp"), self.frame)

        # the group the steer channel turns. Everything below it swings with
        # the wheel, the way the reference rig steers from a module input.
        self.steer_npo = primitive.addTransform(
            self.ctl_grp, self.getName("steer_npo"), self.frame)

        contact = transform.setMatrixPosition(
            self.frame, self.guide.pos["bottom"])

        self.bottom_npo = primitive.addTransform(
            self.steer_npo, self.getName("bottom_npo"), contact)

        self.bottom_ctl = self.addCtl(
            self.bottom_npo, "bottom_ctl", contact, self.color_ik, "square",
            w=self.radius * 2.0 * self.settings["ctlSize"],
            d=self.radius * 2.0 * self.settings["ctlSize"],
            ro=datatypes.Vector([0, 0, 0]),
            tp=self.parentCtlTag, guide_loc_ref="bottom")

        # the wheel never turns on its own axle by hand: that is what the
        # manual spin channel and the roll are for
        attribute.setKeyableAttributes(
            self.bottom_ctl, ["tx", "ty", "tz", "ry", "rz"])
        attribute.setInvertMirror(self.bottom_ctl, MIRROR_CHANNELS)

        parent = self._add_tweak(self.bottom_ctl, "bottomTweak", contact,
                                 self.radius * 1.7)

        # the hub, one radius up from the contact
        hub = transform.setMatrixPosition(self.frame, self.guide.pos["root"])

        self.center_pos = primitive.addTransform(
            parent, self.getName("center_pos"), hub)

        self.center_npo = primitive.addTransform(
            self.center_pos, self.getName("center_npo"), hub)

        self.center_ctl = self.addCtl(
            self.center_npo, "center_ctl", hub, self.color_fk, "circle",
            w=self.radius * 1.8 * self.settings["ctlSize"],
            ro=datatypes.Vector([0, math.pi * 0.5, 0]),
            degree=1, tp=self.bottom_ctl, guide_loc_ref="root")

        attribute.setKeyableAttributes(
            self.center_ctl, ["tx", "ty", "tz", "ry", "rz"])
        attribute.setInvertMirror(self.center_ctl, MIRROR_CHANNELS)

        self.hub_ctl = self._add_tweak(self.center_ctl, "centerTweak", hub,
                                       self.radius * 1.1)

    # -----------------------------------------------------
    def _add_tweak(self, parent, name, m, width):
        """A small control on top of a main one, hidden by default.

        Returns whichever transform the next layer should hang off: the tweak
        when there is one, the control itself when the setting is off.
        """

        if not self.use_tweaks:
            return parent

        npo = primitive.addTransform(parent, self.getName(name + "_npo"), m)

        ctl = self.addCtl(
            npo, name + "_ctl", m, self.color_fk, "circle",
            w=width * self.settings["ctlSize"],
            ro=datatypes.Vector([0, math.pi * 0.5, 0]),
            degree=3, tp=parent)

        attribute.setKeyableAttributes(
            ctl, ["tx", "ty", "tz", "ry", "rz"])
        attribute.setInvertMirror(ctl, MIRROR_CHANNELS)

        self.tweak_ctl.append(ctl)

        return ctl

    # -----------------------------------------------------
    def _add_spin(self):
        """The stack the wheel actually turns on, and the joint under it."""

        hub = transform.setMatrixPosition(self.frame, self.guide.pos["root"])

        # manual spin, then the roll of this frame, then everything rolled
        # so far. Three groups and not one, so each source can be read on its
        # own and the expression only ever writes to the last of them.
        self.spin_grp = primitive.addTransform(
            self.hub_ctl, self.getName("spin"), hub)
        self.frame_grp = primitive.addTransform(
            self.spin_grp, self.getName("frameRoll"), hub)
        self.rolled_grp = primitive.addTransform(
            self.frame_grp, self.getName("rolled"), hub)
        self.jnt_ref = primitive.addTransform(
            self.rolled_grp, self.getName("wheel_ref"), hub)

        # where the wheel points. The auto roll reads the direction off this,
        # so it swings with the steering like everything else here.
        self.direction_loc = primitive.addTransform(
            self.hub_ctl, self.getName("direction_loc"),
            transform.setMatrixPosition(
                self.frame,
                self.guide.pos["root"] + self.forward * self.radius))
        self.direction_loc.attr("visibility").set(False)

        # two locators one unit apart, so the roll can tell how much the rig
        # itself is scaled and not roll faster because of it
        scale_grp = primitive.addTransform(
            self.hub_ctl, self.getName("moduleScale_grp"), self.frame)
        scale_grp.attr("visibility").set(False)

        self.scale_loc = []
        for name, offset in (("moduleScaleA", 0.0), ("moduleScaleB", 1.0)):
            self.scale_loc.append(primitive.addTransform(
                scale_grp, self.getName(name + "_loc"),
                transform.setMatrixPosition(
                    self.frame,
                    self.guide.pos["root"] + self.forward * offset)))

        self.jnt_pos.append(
            [self.jnt_ref, "wheel", "component_jnt_org", False])

    # -----------------------------------------------------
    def _add_position_readers(self):
        """Where the hub is now, and where it was on the frame before.

        Both live in a group that does not inherit the component transform,
        so the pair reads world positions: a wheel carried along by the rig
        it belongs to has to roll, not only one dragged by its own control.
        """

        self.pos_grp = primitive.addTransform(
            self.root, self.getName("autoRoll_grp"))
        self.pos_grp.attr("inheritsTransform").set(False)
        for att in ("translate", "rotate", "shear"):
            self.pos_grp.attr(att).set(0, 0, 0)
        self.pos_grp.attr("scale").set(1, 1, 1)
        self.pos_grp.attr("visibility").set(False)

        hub = transform.setMatrixPosition(self.frame, self.guide.pos["root"])

        self.current_pos = primitive.addTransform(
            self.pos_grp, self.getName("currentPos"), hub)
        self.previous_pos = primitive.addTransform(
            self.pos_grp, self.getName("previousPos"), hub)

        node.createMultMatrixNode(
            self.hub_ctl.attr("worldMatrix"),
            self.current_pos.attr("parentInverseMatrix"),
            self.current_pos, "t")

    # =====================================================
    # ATTRIBUTES
    # =====================================================
    def addAttributes(self):
        """Create the anim and setup rig attributes for the component"""

        self.steer_att = self.addAnimParam(
            "steer", "Steer", "double", 0.0, -360.0, 360.0)

        self.spin_att = self.addAnimParam(
            "manualSpin", "Manual Spin", "double", 0.0)

        self.autoroll_att = self.addAnimParam(
            "autoRoll", "Auto Roll", "double",
            self.settings["autoRoll"], 0.0, 1.0)

        self.brake_att = self.addAnimParam(
            "brake", "Brake", "double", 0.0, 0.0, 1.0)

        # a switch the animator flips to wipe the roll that has piled up.
        # While it is on the total is held at zero, so it is also the way to
        # start a shot from a known pose.
        self.reset_att = self.addAnimParam(
            "resetRoll", "Reset Roll", "bool", False)

        if self.use_tweaks:
            self.tweak_vis_att = self.addAnimParam(
                "tweakCtlVis", "Tweak Controls", "bool", False)

    # =====================================================
    # OPERATORS
    # =====================================================
    def addOperators(self):
        """Create operators and set the relations for the component rig"""

        self._steer_operators()
        self._roll_operators()

        if self.use_tweaks:
            for ctl in self.tweak_ctl:
                for shape in ctl.getShapes():
                    pm.connectAttr(self.tweak_vis_att,
                                   shape.attr("visibility"))

    # -----------------------------------------------------
    def _steer_operators(self):
        """Steering, and the manual spin."""

        steer = node.createMulNode(self.steer_att, 1.0)
        pm.rename(steer, self.getName("steer_mul"))
        pm.connectAttr(steer.attr("outputX"), self.steer_npo.attr("rotateY"))

        pm.connectAttr(self.spin_att, self.spin_grp.attr("rotateX"))

    # -----------------------------------------------------
    def _roll_operators(self):
        """How far the wheel turned this frame, and the running total."""

        current = node.createDecomposeMatrixNode(
            self.current_pos.attr("worldMatrix"))
        previous = node.createDecomposeMatrixNode(
            self.previous_pos.attr("worldMatrix"))
        heading = node.createDecomposeMatrixNode(
            self.direction_loc.attr("worldMatrix"))
        hub = node.createDecomposeMatrixNode(
            self.hub_ctl.attr("worldMatrix"))

        # how far the hub moved since the frame before
        motion = pm.createNode("plusMinusAverage",
                               n=self.getName("motion_pma"))
        motion.attr("operation").set(2)
        pm.connectAttr(current.attr("outputTranslate"),
                       motion.attr("input3D[0]"))
        pm.connectAttr(previous.attr("outputTranslate"),
                       motion.attr("input3D[1]"))

        squared = node.createMulDivNode(
            motion.attr("output3D"), [2.0, 2.0, 2.0], 3)
        pm.rename(squared, self.getName("motionSquared_mul"))

        summed = pm.createNode("plusMinusAverage",
                               n=self.getName("motionSum_pma"))
        for i, ax in enumerate("XYZ"):
            pm.connectAttr(squared.attr("output" + ax),
                           summed.attr("input1D[%s]" % i))

        length = node.createMulDivNode(
            summed.attr("output1D"), 0.5, 3)
        pm.rename(length, self.getName("motionLength_mul"))

        # A zero motion vector cannot be normalized, and the dot product
        # would come back as nan. The reference rig guards this by testing
        # whether the components of the vector add up to zero, which also
        # fires on a real move like (1, -1, 0); the length is the thing that
        # is actually zero, so test that instead.
        guard = pm.createNode("condition", n=self.getName("motionGuard_cnd"))
        guard.attr("operation").set(0)
        guard.attr("secondTerm").set(0.0)
        guard.attr("colorIfTrue").set(1.0, 1.0, 1.0)
        pm.connectAttr(length.attr("outputX"), guard.attr("firstTerm"))
        pm.connectAttr(motion.attr("output3D"), guard.attr("colorIfFalse"))

        # the way the wheel points, in world
        forward = pm.createNode("plusMinusAverage",
                                n=self.getName("forward_pma"))
        forward.attr("operation").set(2)
        pm.connectAttr(heading.attr("outputTranslate"),
                       forward.attr("input3D[0]"))
        pm.connectAttr(hub.attr("outputTranslate"),
                       forward.attr("input3D[1]"))

        # how much of the move was along it: 1 straight ahead, -1 backwards,
        # 0 sideways, so a wheel pushed across the road does not turn
        along = pm.createNode("vectorProduct", n=self.getName("along_dot"))
        along.attr("operation").set(1)
        along.attr("normalizeOutput").set(True)
        pm.connectAttr(guard.attr("outColor"), along.attr("input1"))
        pm.connectAttr(forward.attr("output3D"), along.attr("input2"))

        travel = node.createMulNode(along.attr("outputX"),
                                    length.attr("outputX"))
        pm.rename(travel, self.getName("travel_mul"))

        # ... times the channels that can hold it back
        stop = pm.createNode("reverse", n=self.getName("stop_rev"))
        pm.connectAttr(self.brake_att, stop.attr("inputX"))
        pm.connectAttr(self.reset_att, stop.attr("inputY"))

        driven = node.createMulNode(travel.attr("outputX"), self.autoroll_att)
        pm.rename(driven, self.getName("autoRoll_mul"))

        braked = node.createMulNode(driven.attr("outputX"),
                                    stop.attr("outputX"))
        pm.rename(braked, self.getName("brake_mul"))

        held = node.createMulNode(braked.attr("outputX"),
                                  stop.attr("outputY"))
        pm.rename(held, self.getName("reset_mul"))

        # one turn of the wheel is its circumference, and the rig may be
        # scaled, so measure that too
        module_scale = node.createDistNode(self.scale_loc[0],
                                           self.scale_loc[1])
        pm.rename(module_scale, self.getName("moduleScale_distance"))

        circumference = node.createMulNode(TAU * self.radius,
                                           module_scale.attr("distance"))
        pm.rename(circumference, self.getName("circumference_mul"))

        turns = node.createDivNode(held.attr("outputX"),
                                   circumference.attr("outputX"))
        pm.rename(turns, self.getName("turns_div"))

        degrees = node.createMulNode(turns.attr("outputX"), 360.0)
        pm.rename(degrees, self.getName("frameRoll_mul"))

        pm.connectAttr(degrees.attr("outputX"),
                       self.frame_grp.attr("rotateX"))

        self._add_roll_expression()

    # -----------------------------------------------------
    def _add_roll_expression(self):
        """Add up what the wheel rolls, frame by frame.

        A wheel has to remember how far it has already turned, and no node
        does that: the total is the sum of every frame before this one. So
        once per frame change the roll of the frame is added to the running
        total and the position of the hub is copied into the one the next
        frame will compare against.

        Everything on the right hand side is read with `getAttr` on purpose.
        Naming a plug there would make the expression depend on it, and the
        total is a plug the expression itself writes: it would be a cycle.
        """

        rolled = self.rolled_grp.name()

        # where the expression remembers which frame it last ran on
        last = attribute.addAttribute(
            self.rolled_grp, "lastFrame", "double", -100000.0,
            keyable=False)

        text = EXPRESSION.format(
            rolled=rolled,
            last=last.name(),
            frame_roll="%s.rotateX" % self.frame_grp.name(),
            current=self.current_pos.name(),
            previous=self.previous_pos.name(),
            reset=self.reset_att.name())

        self.roll_expression = pm.expression(
            n=self.getName("autoRoll_expression"), s=text, ae=True, uc="all")

    # =====================================================
    # CONNECTOR
    # =====================================================
    def setRelation(self):
        """Set the relation beetween object from guide to rig"""

        self.relatives["root"] = self.center_ctl
        self.relatives["bottom"] = self.bottom_ctl
        self.relatives["direction"] = self.center_ctl

        self.controlRelatives["root"] = self.center_ctl
        self.controlRelatives["bottom"] = self.bottom_ctl
        self.controlRelatives["direction"] = self.center_ctl

        self.jointRelatives["root"] = 0
        self.jointRelatives["bottom"] = 0
        self.jointRelatives["direction"] = 0

        self.aliasRelatives["root"] = "wheel"
        self.aliasRelatives["bottom"] = "wheel"

    def connect_standard(self):
        """standard connection definition for the component"""
        self.parent.addChild(self.root)


##########################################################
# THE EXPRESSION
##########################################################

EXPRESSION = """// simple_wheel_01 auto roll
// Adds the roll of this frame to the running total, once per frame change,
// then remembers where the hub was so the next frame has something to
// measure against.
if (frame != `getAttr {last}`) {{
    float $rolled = `getAttr {rolled}.rotateX`;
    float $thisFrame = `getAttr {frame_roll}`;
    {rolled}.rotateX = $rolled + $thisFrame;

    {previous}.translateX = `getAttr {current}.translateX`;
    {previous}.translateY = `getAttr {current}.translateY`;
    {previous}.translateZ = `getAttr {current}.translateZ`;

    {last} = frame;
}}

// Held down, the total goes back to zero and stays there. This one plug is
// named directly and not read with getAttr: that makes the expression depend
// on it, so flipping the switch re-runs this straight away instead of
// waiting for the next frame change.
if ({reset} == 1) {{
    {rolled}.rotateX = 0;
}}
"""


##########################################################
# HELPERS
##########################################################


def _matrix_axis(m, i):
    """Normalized axis `i` of a matrix."""
    v = datatypes.Vector(m[i][0], m[i][1], m[i][2])
    if v.length() < 1e-9:
        return datatypes.Vector(0, 0, 0)
    return v.normal()
