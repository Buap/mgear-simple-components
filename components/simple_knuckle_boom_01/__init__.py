"""Component Simple Knuckle Boom 01 module.

Shifter rebuild of the folding boom of the reference lift rig: three arms
with a knuckle between each pair, driven by one IK control at the end of the
last arm.

The chain
---------
Six pins, from the turntable up::

    root    first arm    (seg0)
    knee0   first knuckle (seg1)  rides the first arm
    arm1    second arm   (seg2)
    knee1   second knuckle (seg3) rides the second arm
    arm2    third arm    (seg4)
    end     the point the IK control pulls

The reference rig solves this with one `ikSCsolver` handle over a joint per
pin, the knuckle joints with their rotation locked. That is what makes it
unfold the way it does: the single chain solver shares the turn between the
three free joints, a little on the first arm and more on the second and the
third, and since the knuckles cannot turn, each one stays fixed on the arm
below it. This component builds exactly that chain, hidden, and the segments
follow its joints. Nothing limits the arms, as in the reference rig: pulled
far enough they pass through each other or the ground.

Why not a smarter solver
------------------------
A home made solver with stiffness per arm, limits and a soft wall against the
arms crossing was tried first on the lift (see NOTES.md). It reached less,
jumped more, and needed a dozen settings; the single chain solver over the
real pins is smooth, reaches everywhere and has none.

`ikSpringSolver` does not work here: the boom folds as a zigzag, with the
bends going opposite ways, and the spring solver only handles chains that all
bend the same way (legs). `ikRPsolver` reaches but twists the arms into wild
poses. And the knuckles have to be joints of the chain: the same single chain
solver over the three arm pins only - no knuckle joints - crossed the second
arm through the first in most poses.
"""

import pymel.core as pm

from mgear.shifter import component

from mgear.core import attribute, node, primitive, transform, vector


# the pins, in chain order, and which of them are knuckles
PINS = ("root", "knee0", "arm1", "knee1", "arm2", "end")
KNUCKLES = (1, 3)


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

        self.pins = [self.guide.pos[name] for name in PINS]

        # the frame the segments rest in: the orientation of the guide root
        self.frame = transform.setMatrixPosition(
            self.guide.tra["root"], self.pins[0])
        span = vector.getDistance(self.pins[0], self.pins[1])
        self.ctl_size = span * 0.12 * self.settings["ctlSize"]

        self._add_segments()
        self._add_ik_control()
        self._add_ik_chain()

    # -----------------------------------------------------
    def _add_segments(self):
        """One transform per arm and knuckle, resting on its pin.

        These are what the rest of the rig hangs off and what the joints
        follow. They keep the orientation of the guide root, so a piece of
        the machine parented to one sits the same way it did in the guide.
        """

        self.seg = []
        for i, pos in enumerate(self.pins[:-1]):
            m = transform.setMatrixPosition(self.frame, pos)
            seg = primitive.addTransform(
                self.root, self.getName("seg%s" % i), m)
            self.seg.append(seg)
            self.jnt_pos.append([seg, i])

    # -----------------------------------------------------
    def _add_ik_control(self):
        """The control at the end of the last arm.

        With `yawPivot` its `ry` swings it round the turntable axis (the
        vertical through the root pin), so a turntable that aims at the
        control turns with it. The swing is done by a group on the axis,
        `ikYaw`, turned by the control's own `ry`; `ik_cns` turns back by
        the same amount around the control, so the control ends up turned
        once, not twice, and its pivot stays on itself.
        """

        m = transform.setMatrixPosition(self.frame, self.pins[-1])

        self.ik_top = self.ik_yaw = None
        parent = self.root
        if self.settings["yawPivot"]:
            self.ik_yaw = primitive.addTransform(
                self.root, self.getName("ikYaw"),
                transform.setMatrixPosition(self.frame, self.pins[0]))
            parent = self.ik_yaw

        self.ik_cns = primitive.addTransform(
            parent, self.getName("ik_cns"), m)
        self.ik_top = self.ik_yaw or self.ik_cns

        self.ik_ctl = self.addCtl(
            self.ik_cns, "ik_ctl", m, self.color_ik, "cube",
            w=self.ctl_size, h=self.ctl_size, d=self.ctl_size,
            tp=self.parentCtlTag, guide_loc_ref="end")

        keys = ["tx", "ty", "tz"]
        if self.settings["yawPivot"]:
            keys.append("ry")
        attribute.setKeyableAttributes(self.ik_ctl, keys)

    # -----------------------------------------------------
    def _add_ik_chain(self):
        """The hidden chain the single chain solver turns.

        A joint on every pin, drawn and oriented the way Maya draws a chain:
        `joint -orientJoint xyz -secondaryAxisOrient yup`, X along the arm, Y
        towards world up. Keep it that way. The single chain solver over a
        folded zigzag is sensitive to the joint frames: the same pins with
        the hinge kept on one fixed axis for every joint (Y pointing down on
        the arms that run backwards) leave it turning the whole chain as a
        stick, and a joint orient written wrong let it drift out of its
        plane. Drawn this way it unfolds like the reference rig, stays in
        its plane and comes back to the guide pose with the control.

        The knuckle joints get their rotation locked: the solver leaves
        locked channels alone, so a knuckle stays fixed on the arm below it.
        """

        self.ik_grp = primitive.addTransform(
            self.root, self.getName("ikChain_grp"), self.frame)
        self.ik_grp.attr("visibility").set(False)

        pm.select(clear=True)
        self.chain = [
            pm.joint(n=self.getName("ikChain%s_jnt" % i), p=pos)
            for i, pos in enumerate(self.pins)]
        self.ik_grp.addChild(self.chain[0])
        pm.joint(self.chain[0], e=True, orientJoint="xyz",
                 secondaryAxisOrient="yup", children=True,
                 zeroScaleOrient=True)
        pm.select(clear=True)
        for jnt in self.chain:
            jnt.attr("visibility").set(False)

        if self.settings["lockKnuckles"]:
            for i in KNUCKLES:
                for ch in ("rx", "ry", "rz"):
                    self.chain[i].attr(ch).setLocked(True)

        # The handle does not ride the control: it rides a goal inside the
        # boom that is always in the plane of the boom (see addOperators).
        self.ik_goal = primitive.addTransform(
            self.root, self.getName("ikGoal"),
            transform.setMatrixPosition(self.frame, self.pins[-1]))
        self.ikh = primitive.addIkHandle(
            self.ik_goal, self.getName("ikh"), self.chain, "ikSCsolver")
        self.ikh.attr("visibility").set(False)

    # =====================================================
    # ATTRIBUTES
    # =====================================================
    def addAttributes(self):
        """Create the anim and setup rig attributes for the component"""
        return

    # =====================================================
    # OPERATORS
    # =====================================================
    def addOperators(self):
        """Create operators and set the relations for the component rig"""

        # the segments follow the chain. Made here, with the boom still in
        # its guide pose, so the offsets are the rest offsets.
        for i, seg in enumerate(self.seg):
            cns = pm.parentConstraint(self.chain[i], seg, mo=True)
            pm.rename(cns, self.getName("seg%s_cns" % i))

        self._goal_operators()

        if self.ik_yaw:
            # the group on the axis swings the control round the machine,
            # ik_cns turns it back around itself
            pm.connectAttr(self.ik_ctl.attr("ry"), self.ik_yaw.attr("ry"))
            back = node.createMulNode(self.ik_ctl.attr("ry"), -1.0)
            pm.rename(back, self.getName("ikYawBack_mul"))
            pm.connectAttr(back.attr("outputX"), self.ik_cns.attr("ry"))

    # -----------------------------------------------------
    def _goal_operators(self):
        """Put the IK goal in the plane of the boom.

        The control is read in the space of the component root, which sits
        on the root pin and turns with the turntable around the vertical
        through it. Its height there, and its distance from that vertical,
        do not depend on how far the turntable has turned, so the goal built
        from them - at that height and distance, straight ahead in the
        boom plane - is in the plane whatever the order Maya evaluates the
        turntable and the solver in. Fed the control straight, the solver
        sometimes ran before the turntable had turned, found the target off
        the plane, bent the boom sideways, and kept it bent.
        """

        local = node.createMultMatrixNode(
            self.ik_ctl.attr("worldMatrix[0]"),
            self.root.attr("worldInverseMatrix[0]"))
        pm.rename(local, self.getName("ikGoal_mmx"))
        dm = node.createDecomposeMatrixNode(local.attr("matrixSum"))
        pm.rename(dm, self.getName("ikGoal_dm"))

        # distance from the vertical through the root pin
        sq = pm.createNode("multiplyDivide", n=self.getName("ikGoalSq_mul"))
        for ax, src in (("X", "outputTranslateX"), ("Y", "outputTranslateZ")):
            pm.connectAttr(dm.attr(src), sq.attr("input1" + ax))
            pm.connectAttr(dm.attr(src), sq.attr("input2" + ax))
        total = pm.createNode("plusMinusAverage",
                              n=self.getName("ikGoalSq_pma"))
        pm.connectAttr(sq.attr("outputX"), total.attr("input1D[0]"))
        pm.connectAttr(sq.attr("outputY"), total.attr("input1D[1]"))
        dist = pm.createNode("multiplyDivide",
                             n=self.getName("ikGoalDist_pow"))
        dist.attr("operation").set(3)
        pm.connectAttr(total.attr("output1D"), dist.attr("input1X"))
        dist.attr("input2X").set(0.5)

        # straight ahead is the way the end pin lies from the root at rest
        rest = self.ik_goal.attr("translate").get()
        ahead = -1.0 if rest[2] < 0 else 1.0
        signed = node.createMulNode(dist.attr("outputX"), ahead)
        pm.rename(signed, self.getName("ikGoalAhead_mul"))

        self.ik_goal.attr("tx").set(0.0)
        pm.connectAttr(dm.attr("outputTranslateY"), self.ik_goal.attr("ty"))
        pm.connectAttr(signed.attr("outputX"), self.ik_goal.attr("tz"))

    # =====================================================
    # CONNECTOR
    # =====================================================
    def setRelation(self):
        """Set the relation beetween object from guide to rig"""

        last = len(self.seg) - 1
        for i, name in enumerate(PINS):
            k = min(i, last)
            self.relatives[name] = self.seg[k]
            self.controlRelatives[name] = self.ik_ctl
            self.jointRelatives[name] = k
            self.aliasRelatives[name] = "seg%s" % k

    def connect_standard(self):
        """standard connection definition for the component"""
        self.parent.addChild(self.root)

        # A boom on a turntable that turns towards the IK control: the
        # control cannot ride the turntable, or it would turn itself.
        if self.settings.get("ikGlobal", True):
            self.rig.global_ctl.addChild(self.ik_top)
