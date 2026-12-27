"""Component Simple Robot Leg 01 module.

The leg of the robot on standard Maya nodes: an IK/FK chain of hinges, every
one of them turning around a single axis, with no plug-in behind it. The IK
is the one `simple_robot_arm_02` has; what is different is the far end.

The leg
-------
The guide is a chain of locators, each of them a hinge::

    root      hip, the first hinge
    0_loc     hip, the second hinge. The thigh starts here
    1_loc     hip, the third hinge: the roll of the thigh
    2_loc     the knee
    3_loc     the ankle. The shin ends here, and so does the IK
    4_loc...  what else the foot has, up to two more hinges

There is no locator for an end: an arm ends in a hand that is free to turn,
a leg ends in an ankle that is a hinge like the rest, and the last locator is
the last hinge.

A hinge keeps the full orientation of its guide locator and the `axes`
setting says which axis of it the hinge turns around. On top of that:

  - the second hinge is square to the first and to the third
  - the third hinge turns around the thigh, the line from the second hinge
    to the knee
  - the knee is square to the thigh and to the shin
  - the hinges of the foot are square to each other

The build checks all of it and says which one a guide breaks.

The IK
------
Hip and knee are solved the way the arm is: a hidden two bone chain from the
second hinge to the ankle with an `ikRPsolver` and a pole vector, its elbow
read as the knee and the orientation of its upper bone split into the three
hip hinges by a `decomposeMatrix`, over a few passes because the second hinge
is carried around by the first. See `simple_robot_arm_02` for the reasoning.

Two things are added to that.

Passes that are checked. The passes take care of the second hinge being
carried around, but not of a skeleton that is a little off what the two bone
chain takes it for - a roll axis a tenth of a degree off the line of the
thigh is enough to leave the ankle a tenth of a unit from the control, on a
leg this long. So what the passes found is put on a copy of the hinges, the
ankle of that copy is measured against the control, and one more pass aims at
the control moved by what was missing. `CHECKS` times over, each on top of
the one before.

The foot. A foot on the ground has to stay as the IK control has it while
the leg moves above it, so the hinges of the foot are driven too: the turn
from where the shin has got to, to where the control wants the foot, split
over the hinges the foot has. With two of them that is pitch and roll. What
they cannot do - turn the foot about the shin - is done by the leg. The pole
vector control rides the IK control and sits straight ahead of the ankle, so
the plane the leg folds in always has the way the foot points in it: turning
the foot turns the knee with it, the way a leg does, and pitch and roll are
then all that is left for the foot to do.

Where the IK control lives
--------------------------
Not under the component. A leg hangs off the hips and the component goes
where they go, but a foot that is on the ground has to stay there: the IK
control sits under the global control of the rig instead, unless the `ikGlobal`
setting is off or spaces are listed for it in the IK reference array.

The layers
----------
One chain, with the IK on a layer above each FK control::

    fk<i>_npo -> fk<i>_ik -> fk<i>_ctl -> fk<i+1>_npo ...

    fk<i>_ik = (solved - fk) * blend

so the FK controls ride the leg in both modes.
"""

import math

import maya.api.OpenMaya as om
import pymel.core as pm
from pymel.core import datatypes

from mgear.shifter import component

from mgear.core import attribute, node, primitive, transform


AXES = "xyz"

# how the circle icon, which lies flat in XZ, has to be turned for its normal
# to run down each of the three axes: the ring then reads as the hinge
RING_ROTATION = {"x": datatypes.Vector(0, 0, math.pi * 0.5),
                 "y": datatypes.Vector(0, 0, 0),
                 "z": datatypes.Vector(math.pi * 0.5, 0, 0)}

# the hinges that are the knee and the ankle: three hip hinges come first
KNEE = 3
ANKLE = 4

# the most hinges a foot can have, the ankle among them: three turns are all
# an orientation has
FOOT_HINGES = 3

# How many times the two bone chain is solved to find where the second hinge
# is. The first pass starts from where it rests, every other one from where
# the pass before puts it.
PASSES = 4

# ... and how many times more with the answer checked against the hinges
# themselves, each time aiming past the control by what was still missing.
CHECKS = 2

# the angle a straight leg is told to fold by, the preferred angle of the
# knee of the two bone chain, in degrees
PREFERRED = 30.0

# how far off square, in degrees, an axis may be before the build says so
SQUARE = 1.0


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

        # ---------------------------------------------- the guide
        names = ["root"]
        while "%s_loc" % (len(names) - 1) in self.guide.tra:
            names.append("%s_loc" % (len(names) - 1))

        self.hinge_names = names
        self.count = len(names)

        if self.count <= ANKLE:
            raise RuntimeError(
                "%s: a leg needs at least five guide elements - three hip "
                "hinges, the knee and the ankle - and this guide has %s."
                % (self.fullName, self.count))
        if self.count > ANKLE + FOOT_HINGES:
            raise RuntimeError(
                "%s: the foot has %s hinges, the ankle among them, and "
                "three is the most the IK can drive."
                % (self.fullName, self.count - ANKLE))

        self.frames = [_frame(self.guide.tra[name]) for name in names]
        self.axes = parse_axes(self.settings["axes"], self.count)

        # the icons are sized off the two long bones, so the leg reads the
        # same whatever the guide was scaled to
        self.positions = [self.guide.pos[name] for name in names]
        self.bone = ((self.positions[KNEE] - self.positions[1]).length()
                     + (self.positions[ANKLE]
                        - self.positions[KNEE]).length()) / 6.0
        if self.bone < 1e-5:
            self.bone = self.size
        self.ctl_size = self.bone * self.settings["ctlSize"]

        self._measure()

        self._add_chain()
        self._add_ik()
        self._add_solver()

        # ---------------------------------------------- joints
        for i, ctl in enumerate(self.fk_ctl):
            self.jnt_pos.append([ctl, i])

    # -----------------------------------------------------
    def _measure(self):
        """What the guide says about the leg, and whether it is one."""

        # the axis every hinge turns around, in world
        self.hinge = [_axis(frame, AXES.index(axis))
                      for frame, axis in zip(self.frames, self.axes)]

        self.hip = self.positions[1]
        self.knee = self.positions[KNEE]
        self.ankle = self.positions[ANKLE]

        upper = self.knee - self.hip
        lower = self.ankle - self.knee
        self.upper_length = upper.length()
        self.lower_length = lower.length()

        if self.upper_length < 1e-5 or self.lower_length < 1e-5:
            raise RuntimeError(
                "%s: the thigh or the shin has no length. The second "
                "hinge, the knee and the ankle have to be three different "
                "places." % self.fullName)

        self.upper_dir = upper.normal()
        self.lower_dir = lower.normal()

        # ---------------------------------------------- is it a leg
        complaints = []

        def square(a, b, what):
            off = abs(90.0 - math.degrees(math.acos(
                max(-1.0, min(1.0, a * b)))))
            if off > SQUARE:
                complaints.append("%s (off by %.1f degrees)" % (what, off))

        def along(a, b, what):
            off = math.degrees(math.acos(max(-1.0, min(1.0, abs(a * b)))))
            if off > SQUARE:
                complaints.append("%s (off by %.1f degrees)" % (what, off))

        square(self.hinge[0], self.hinge[1],
               "the second hinge is not square to the first")
        square(self.hinge[1], self.hinge[2],
               "the second hinge is not square to the third")
        along(self.hinge[2], self.upper_dir,
              "the third hinge does not turn around the thigh")
        square(self.hinge[KNEE], self.upper_dir,
               "the knee is not square to the thigh")
        square(self.hinge[KNEE], self.lower_dir,
               "the knee is not square to the shin")
        for i in range(ANKLE, self.count):
            for j in range(i + 1, self.count):
                square(self.hinge[i], self.hinge[j],
                       "foot hinge %s is not square to foot hinge %s"
                       % (i, j))

        if abs(self.hinge[0] * self.hinge[2]) > math.cos(math.radians(5.0)):
            raise RuntimeError(
                "%s: the first and the third hip hinge turn around the "
                "same line, so the hip has two axes and not three. Check "
                "the hinge axes in the settings." % self.fullName)

        if complaints:
            pm.displayWarning(
                "%s: this guide is not the leg the component is made for, "
                "and the IK will miss by as much: %s. Check the hinge axes "
                "in the settings." % (self.fullName, "; ".join(complaints)))

        # ---------------------------------------------- which way it folds
        # how far the guide has the knee folded, around its own hinge
        self.fold = math.atan2(
            (self.upper_dir ^ self.lower_dir) * self.hinge[KNEE],
            self.upper_dir * self.lower_dir)
        self.is_straight = abs(self.fold) < math.radians(0.5)

        side = int(self.settings["kneeSide"])
        if side == 1:
            self.fold_sign = 1.0
        elif side == 2:
            self.fold_sign = -1.0
        elif not self.is_straight:
            self.fold_sign = 1.0 if self.fold > 0.0 else -1.0
        else:
            self.fold_sign = 1.0
            pm.displayWarning(
                "%s: the guide is drawn with the knee straight and the "
                "side it folds to is left on Auto, so the positive turn of "
                "the knee hinge is taken. Set it in the component settings "
                "if the leg folds the wrong way." % self.fullName)

    # -----------------------------------------------------
    def _add_chain(self):
        """The hinges: rest frame, IK layer and FK control of each."""

        # the space the IK is read in. It never moves under the root.
        self.chain_org = primitive.addTransform(
            self.root, self.getName("chain_org"),
            transform.getTransform(self.root))

        self.fk_npo = []
        self.fk_ik = []
        self.fk_ctl = []

        parent = self.chain_org
        tag = self.parentCtlTag

        for i, (name, axis) in enumerate(zip(self.hinge_names, self.axes)):
            m = self.frames[i]

            npo = primitive.addTransform(
                parent, self.getName("fk%s_npo" % i), m)
            ik = primitive.addTransform(
                npo, self.getName("fk%s_ik" % i), m)

            ctl = self.addCtl(
                ik,
                "fk%s_ctl" % i,
                m,
                self.color_fk,
                "circle",
                w=self.ctl_size * 0.7,
                ro=RING_ROTATION[axis],
                tp=tag,
                guide_loc_ref=name)

            # one axis, and that is the whole point of the component
            attribute.setKeyableAttributes(ctl, ["r" + axis])

            self.fk_npo.append(npo)
            self.fk_ik.append(ik)
            self.fk_ctl.append(ctl)

            parent = ctl
            tag = ctl

        # The knee folds one way only: it stops where the leg is stretched
        # out. The IK cannot fold it back either, a two bone chain never
        # does, so this is the FK control being held to the same rule.
        if self.settings["kneeLimit"]:
            straight = -self.fold
            if self.fold_sign > 0.0:
                limit = (min(straight, 0.0), straight + math.pi)
            else:
                limit = (straight - math.pi, max(straight, 0.0))

            axis = self.axes[KNEE]
            pm.transformLimits(
                self.fk_ctl[KNEE],
                **{"r" + axis: [math.degrees(v) for v in limit],
                   "er" + axis: (True, True)})

    # -----------------------------------------------------
    def _add_ik(self):
        """The IK control on the ankle, and the pole vector."""

        m = self.frames[ANKLE]

        self.ik_cns = primitive.addTransform(
            self.root, self.getName("ik_cns"), m)

        self.ik_ctl = self.addCtl(
            self.ik_cns,
            "ik_ctl",
            m,
            self.color_ik,
            "cube",
            w=self.ctl_size * 1.2,
            h=self.ctl_size * 1.2,
            d=self.ctl_size * 1.2,
            tp=self.parentCtlTag)

        attribute.setKeyableAttributes(
            self.ik_ctl, ["tx", "ty", "tz", "ro", "rx", "ry", "rz"])

        # The frame of a mirrored guide is negated on all three axes (see
        # `_frame`): the same rotation values then give the mirrored pose,
        # and it is the translation that has to be flipped.
        attribute.setInvertMirror(self.ik_ctl, ["tx", "ty", "tz"])

        self.ik_ref = primitive.addTransform(
            self.ik_ctl, self.getName("ik_ref"), m)

        # ---------------------------------------------- pole vector
        # In the plane the leg folds in, on the side the knee goes to: a
        # pole anywhere else would turn the leg the moment it is built. A
        # leg drawn straight has no knee sticking out to show the side, so
        # it is folded the way it will fold to find it.
        lower = self.lower_dir
        if self.is_straight:
            lower = _turn(self.lower_dir, self.hinge[KNEE],
                          self.fold_sign * math.radians(PREFERRED))

        line = (self.knee + lower * self.lower_length - self.hip).normal()
        out = self.knee - self.hip
        out = (out - line * (out * line)).normal()

        # Under the IK control and straight ahead of the ankle, unless the
        # setting says otherwise. The hinges of a foot cannot turn it about
        # the shin, so the leg has to: with the pole there the plane the
        # leg folds in always holds the way the foot points, and a foot
        # that is turned takes the knee round with it.
        #
        # "Ahead" is square to the shin, on the side the knee is on. In
        # front of the knee would not do: that is ahead and up, and the up
        # in it tilts the plane as soon as the foot is moved to a side.
        if self.settings["upvFollow"]:
            ahead = out - self.lower_dir * (out * self.lower_dir)
            parent = self.ik_ctl
            pos = self.ankle + ahead.normal() * self.bone * 2.5
        else:
            parent = self.root
            pos = self.knee + out * self.bone * 2.5

        self.upv_cns = primitive.addTransformFromPos(
            parent, self.getName("upv_cns"), pos)

        self.upv_ctl = self.addCtl(
            self.upv_cns,
            "upv_ctl",
            transform.getTransform(self.upv_cns),
            self.color_ik,
            "diamond",
            w=self.ctl_size * 0.3,
            tp=self.ik_ctl)

        attribute.setKeyableAttributes(self.upv_ctl, ["tx", "ty", "tz"])
        attribute.setInvertMirror(self.upv_ctl, ["tx"])

        # A line from the control to the knee it steers. mGear has a curve
        # for this, but it is driven by a node out of the mGear plug-in,
        # and this rig is meant to open with nothing installed: two points
        # read off two world matrices do the same.
        self.upv_line = pm.curve(
            n=self.getName("visalRef"), d=1,
            p=[(0, 0, 0), (0, 0, 0)], k=[0, 1])
        self.root.addChild(self.upv_line)
        self.upv_line.attr("inheritsTransform").set(False)
        for channel in ("translate", "rotate"):
            self.upv_line.attr(channel).set(0, 0, 0)
        self.upv_line.attr("scale").set(1, 1, 1)
        self.upv_line.attr("overrideEnabled").set(True)
        self.upv_line.attr("overrideDisplayType").set(1)

    # -----------------------------------------------------
    def _add_solver(self):
        """The two bone chains the hinges are read off, one per pass."""

        self.solver_org = primitive.addTransform(
            self.chain_org, self.getName("ikSolver_org"),
            transform.getTransform(self.chain_org))
        self.solver_org.attr("visibility").set(False)

        # the frame of the two bones: X down the bone, Z the axis of the
        # knee hinge, so the chain folds around the very line the knee of
        # the leg turns on
        upper_m = _bone_matrix(self.upper_dir, self.hinge[KNEE], self.hip)
        lower_m = _bone_matrix(self.lower_dir, self.hinge[KNEE], self.knee)
        end_m = transform.setMatrixPosition(lower_m, self.ankle)

        self.pass_pivot = []
        self.pass_chain = []
        self.pass_handle = []

        # ---------------------------------------------- the checked passes
        # Per check: a copy of the hinges up to the knee, to be turned by
        # what the pass before found, with a point where its ankle comes
        # out - and the point that pass is then sent to instead of the IK
        # control.
        self.probe = []
        self.probe_end = []
        self.aim = []
        for c in range(CHECKS):
            turns = []
            parent = self.solver_org
            for i in range(KNEE + 1):
                npo = primitive.addTransform(
                    parent, self.getName("ikCheck%s_hinge%s_npo" % (c, i)),
                    self.frames[i])
                turn = primitive.addTransform(
                    npo, self.getName("ikCheck%s_hinge%s" % (c, i)),
                    self.frames[i])
                turns.append(turn)
                parent = turn
            self.probe.append(turns)
            self.probe_end.append(primitive.addTransformFromPos(
                parent, self.getName("ikCheck%s_ankle" % c), self.ankle))
            self.aim.append(primitive.addTransformFromPos(
                self.solver_org, self.getName("ikCheck%s_aim" % c),
                self.ankle))

        for k in range(PASSES + CHECKS):
            # Where this pass has the second hinge: carried around the
            # first one by the angle the pass before found for it. The
            # first pass has nothing to go by and starts from the rest.
            # (the rest frame of the first hinge on a parent of its own, so
            # the pivot rests at zero and the angle can go straight on it)
            pivot_npo = primitive.addTransform(
                self.solver_org, self.getName("ikPass%s_pivot_npo" % k),
                self.frames[0])
            pivot = primitive.addTransform(
                pivot_npo, self.getName("ikPass%s_pivot" % k),
                self.frames[0])
            start = primitive.addTransformFromPos(
                pivot, self.getName("ikPass%s_start" % k), self.hip)

            chain = []
            parent = start
            for name, m in (("upper", upper_m), ("lower", lower_m),
                            ("end", end_m)):
                joint = primitive.addJoint(
                    parent, self.getName("ikPass%s_%s" % (k, name)), m)
                # the orientation into the joint orient: what is left on
                # the rotate channels is the turn of the solve alone
                pm.makeIdentity(joint, apply=True, r=True)
                chain.append(joint)
                parent = joint

            # the way a straight chain is told which way to fold
            chain[1].attr("preferredAngleZ").set(
                self.fold_sign * PREFERRED)

            handle = primitive.addIkHandle(
                self.aim[k - PASSES] if k >= PASSES else self.ik_ref,
                self.getName("ikPass%s_ikh" % k), chain,
                "ikRPsolver", self.upv_ctl)

            self.pass_pivot.append(pivot)
            self.pass_chain.append(chain)
            self.pass_handle.append(handle)

    # =====================================================
    # ATTRIBUTES
    # =====================================================
    def addAttributes(self):
        """Create the anim and setup rig attributes for the component"""

        self.blend_att = self.addAnimParam(
            "blend", "Fk/Ik Blend", "double", self.settings["blend"], 0, 1)

        if self.settings["ikrefarray"]:
            ref_names = self.get_valid_alias_list(
                self.settings["ikrefarray"].split(","))
            if len(ref_names) > 1:
                self.ikref_att = self.addAnimEnumParam(
                    "ikref", "Ik Ref", 0, ref_names)

    # =====================================================
    # OPERATORS
    # =====================================================
    def addOperators(self):
        """Create operators and set the relations for the component rig"""

        left, right, lean, sign = self._hip_frame()

        goal = self._place(self.ik_ref, "ikGoal")

        solved = None
        aimed = goal
        for k in range(PASSES + CHECKS):
            if k >= PASSES:
                aimed = self._aim_pass(k - PASSES, solved, goal, aimed)

            solved = self._read_pass(k, left, right, lean, sign)

            # ... and the next pass starts from where this one has the
            # second hinge
            if k + 1 < PASSES + CHECKS:
                pm.connectAttr(
                    solved[0],
                    self.pass_pivot[k + 1].attr(
                        "rotate" + self.axes[0].upper()))

        # hip and knee first: the foot is read against the shin they give
        for i in range(KNEE + 1):
            self._drive(i, solved[i])

        for i, angle in zip(range(ANKLE, self.count), self._read_foot()):
            self._drive(i, angle)

        # the two ends of the pole vector line
        shape = self.upv_line.getShape()
        for i, end in enumerate((self.upv_ctl, self.fk_ctl[KNEE])):
            place = node.createDecomposeMatrixNode(end.attr("worldMatrix"))
            pm.rename(place, self.getName("visalRef%s_dm" % i))
            pm.connectAttr(place.attr("outputTranslate"),
                           shape.attr("controlPoints[%s]" % i))

        for shape in (self.ik_ctl.getShapes() + self.upv_ctl.getShapes()
                      + self.upv_line.getShapes()):
            pm.connectAttr(self.blend_att, shape.attr("visibility"))

    # -----------------------------------------------------
    def _place(self, target, name):
        """Where a node is, in the space of the chain."""

        local = node.createMultMatrixNode(
            target.attr("worldMatrix"),
            self.chain_org.attr("worldInverseMatrix"))
        pm.rename(local, self.getName(name + "_mm"))
        out = node.createDecomposeMatrixNode(local.attr("matrixSum"))
        pm.rename(out, self.getName(name + "_dm"))

        return out.attr("outputTranslate")

    def _aim_pass(self, c, solved, goal, aimed):
        """Send a pass to where it has to aim to land on the control.

        The angles the pass before found go on a copy of the hinges. Where
        its ankle comes out is where the leg would put the ankle, which is
        not quite where the control is. This pass is aimed further by what
        is missing::

            aim = where the pass before aimed + (goal - ankle of the copy)

        Returns:
            Attribute: where this pass aims, for the next check to add to.
        """

        for i, turn in enumerate(self.probe[c]):
            pm.connectAttr(solved[i],
                           turn.attr("rotate" + self.axes[i].upper()))

        found = self._place(self.probe_end[c], "ikCheck%s_found" % c)

        missing = pm.createNode(
            "plusMinusAverage", n=self.getName("ikCheck%s_missing" % c))
        missing.attr("operation").set(2)
        pm.connectAttr(goal, missing.attr("input3D[0]"))
        pm.connectAttr(found, missing.attr("input3D[1]"))

        aim = pm.createNode(
            "plusMinusAverage", n=self.getName("ikCheck%s_aim_pma" % c))
        pm.connectAttr(aimed, aim.attr("input3D[0]"))
        pm.connectAttr(missing.attr("output3D"), aim.attr("input3D[1]"))

        pm.connectAttr(aim.attr("output3D"), self.aim[c].attr("translate"))

        return aim.attr("output3D")

    # -----------------------------------------------------
    def _drive(self, i, solved):
        """Put a solved angle on the layer above the FK control of hinge `i`.

        Less what the control itself already turns the hinge by - and less
        what the solve finds at the build pose. That should be nothing, and
        is a few thousandths of a degree: the solver has a tolerance and a
        guide is never drawn to the last digit. Taken off, the build pose is
        the guide pose exactly.
        """

        channel = "rotate" + self.axes[i].upper()

        apart = pm.createNode(
            "plusMinusAverage", n=self.getName("ik%s_minusFk" % i))
        apart.attr("operation").set(2)
        pm.connectAttr(solved, apart.attr("input1D[0]"))
        pm.connectAttr(self.fk_ctl[i].attr(channel),
                       apart.attr("input1D[1]"))
        apart.attr("input1D[2]").set(solved.get())

        blended = pm.createNode(
            "multDoubleLinear", n=self.getName("ik%s_blend" % i))
        pm.connectAttr(apart.attr("output1D"), blended.attr("input1"))
        pm.connectAttr(self.blend_att, blended.attr("input2"))

        pm.connectAttr(blended.attr("output"), self.fk_ik[i].attr(channel))

    # -----------------------------------------------------
    def _hip_frame(self):
        """The constants that turn an orientation into three hinge angles.

        The upper bone of a two bone chain is turned from its rest by
        some rotation `D`, and the three hip hinges have to add up to the
        same: the third turned first, then the second, then the first,
        each about its own axis `a2`, `a1`, `a0` as it rests::

            D = R(a2, t2) * R(a1, t1) * R(a0, t0)

        Were the three axes square to each other that would be an Euler
        rotation and `decomposeMatrix` would hand the angles back. The
        second is square to both others, the third need not be square to
        the first. But the third is then some `a2'` that is, turned about
        the second by a fixed angle - the lean - and a turn about a turned
        axis is the turn itself with that fixed turn undone before it and
        redone after. Moving those out of the way leaves::

            R(a1, lean) * D = R(a2', t2) * R(a1, t1 + lean) * R(a0, t0)

        which is an Euler rotation, in the frame whose X, Y and Z are
        `a2'`, `a1` and `a0`.

        Returns:
            (Matrix, Matrix, float, float): what to multiply the world
            matrix of the upper bone by on the left and on the right
            before it is decomposed in the order xyz, the lean in radians
            to take off the Y of the answer, and the sign of its Z.
        """

        to_base = self._to_base()

        a0, a1, a2 = [(om.MVector(*v) * to_base).normal()
                      for v in self.hinge[:3]]

        # the third axis with what leans along the first taken out
        square = (a2 - a0 * (a2 * a0)).normal()
        lean = math.atan2((square ^ a2) * a1, square * a2)

        # a right handed frame out of the three: its Z is the first axis,
        # or the first axis backwards
        gx, gy = square, a1
        gz = gx ^ gy
        sign = 1.0 if gz * a0 > 0.0 else -1.0

        frame = _rows(gx, gy, gz)

        rest = om.MMatrix(_flat(
            self.pass_chain[0][0].getMatrix(worldSpace=True))) * to_base
        rest = _rotation_only(rest)

        left = frame * om.MQuaternion(lean, a1).asMatrix() * rest.inverse()
        right = frame.transpose()

        return left, right, lean, sign

    def _to_base(self):
        """World into the space the chain is described in."""
        return om.MMatrix(_flat(
            self.chain_org.getMatrix(worldSpace=True))).inverse()

    # -----------------------------------------------------
    def _read_pass(self, k, left, right, lean, sign):
        """The four hinge angles one pass of the two bone chain gives.

        Returns:
            list of Attribute: the angle of the three hip hinges and of
            the knee, in the order of the hinges.
        """

        upper, lower = self.pass_chain[k][0], self.pass_chain[k][1]

        turned = pm.createNode(
            "multMatrix", n=self.getName("ikPass%s_hip_mm" % k))
        turned.attr("matrixIn[0]").set(_pm_matrix(left), type="matrix")
        pm.connectAttr(upper.attr("worldMatrix"), turned.attr("matrixIn[1]"))
        pm.connectAttr(self.chain_org.attr("worldInverseMatrix"),
                       turned.attr("matrixIn[2]"))
        turned.attr("matrixIn[3]").set(_pm_matrix(right), type="matrix")

        euler = pm.createNode(
            "decomposeMatrix", n=self.getName("ikPass%s_hip_dm" % k))
        euler.attr("inputRotateOrder").set(0)
        pm.connectAttr(turned.attr("matrixSum"), euler.attr("inputMatrix"))

        # first hinge: the Z of the answer, the right way round
        first = pm.createNode(
            "multDoubleLinear", n=self.getName("ikPass%s_hinge0" % k))
        pm.connectAttr(euler.attr("outputRotateZ"), first.attr("input1"))
        first.attr("input2").set(sign)

        # second hinge: the Y of the answer, less the lean
        second = pm.createNode(
            "addDoubleLinear", n=self.getName("ikPass%s_hinge1" % k))
        pm.connectAttr(euler.attr("outputRotateY"), second.attr("input1"))
        second.attr("input2").set(-math.degrees(lean))

        return [first.attr("output"),
                second.attr("output"),
                euler.attr("outputRotateX"),
                lower.attr("rotateZ")]

    # -----------------------------------------------------
    def _read_foot(self):
        """The angles that keep the foot the way the IK control has it.

        The foot has to end up turned from its rest by what the IK control
        is turned by, `D_ik`. The shin under it has already been turned by
        the hip and the knee, `D_shin`, so the hinges of the foot have what
        is left to do, the furthest of them turned first::

            R(f1, t1) * R(f0, t0) = D_ik * inverse(D_shin)

        That is an Euler rotation again, in a frame whose axes are the foot
        hinges, with one difference from the hip: a foot with two hinges
        has two of the three angles to give. The third, the turn about the
        axis no hinge has, comes out of the same `decomposeMatrix` and is
        left on the floor. With the pole vector riding the IK control the
        knee turns with the foot, and there is little of it to leave.

        The shin is read off the knee control of the rig itself and not
        off the two bone chain, so whatever the hip and the knee ended up
        doing - passes, blend, an FK control turned on top - the foot
        answers to that.

        Returns:
            list of Attribute: the angle of every foot hinge, the ankle
            first.
        """

        to_base = self._to_base()
        axes = [(om.MVector(*v) * to_base).normal()
                for v in self.hinge[ANKLE:]]

        # A right handed frame with the ankle as its Z and the furthest
        # hinge as its X, the order `decomposeMatrix` takes them apart in.
        # Where the foot has no hinge for an axis, any square one will do.
        gz = axes[0]
        if len(axes) == 1:
            gx = om.MVector(1, 0, 0)
            if abs(gx * gz) > 0.9:
                gx = om.MVector(0, 1, 0)
        else:
            gx = axes[-1]
        gx = (gx - gz * (gx * gz)).normal()
        gy = gz ^ gx
        frame = _rows(gx, gy, gz)

        knee = self.fk_ctl[KNEE]
        ik_rest = _rotation_only(om.MMatrix(_flat(
            self.ik_ref.getMatrix(worldSpace=True))) * to_base)
        knee_rest = _rotation_only(om.MMatrix(_flat(
            knee.getMatrix(worldSpace=True))) * to_base)

        turned = pm.createNode("multMatrix", n=self.getName("ikFoot_mm"))
        turned.attr("matrixIn[0]").set(
            _pm_matrix(frame * ik_rest.inverse()), type="matrix")
        pm.connectAttr(self.ik_ref.attr("worldMatrix"),
                       turned.attr("matrixIn[1]"))
        pm.connectAttr(knee.attr("worldInverseMatrix"),
                       turned.attr("matrixIn[2]"))
        turned.attr("matrixIn[3]").set(
            _pm_matrix(knee_rest * frame.transpose()), type="matrix")

        euler = pm.createNode("decomposeMatrix",
                              n=self.getName("ikFoot_dm"))
        euler.attr("inputRotateOrder").set(0)
        pm.connectAttr(turned.attr("matrixSum"), euler.attr("inputMatrix"))

        # the ankle is the Z of the answer and the furthest hinge its X.
        # A hinge in between is the Y, the right way round or backwards.
        angles = [euler.attr("outputRotateZ")]
        if len(axes) == 3:
            middle = pm.createNode(
                "multDoubleLinear", n=self.getName("ikFoot_hinge1"))
            pm.connectAttr(euler.attr("outputRotateY"),
                           middle.attr("input1"))
            middle.attr("input2").set(1.0 if gy * axes[1] > 0.0 else -1.0)
            angles.append(middle.attr("output"))
        if len(axes) >= 2:
            angles.append(euler.attr("outputRotateX"))

        return angles

    # =====================================================
    # CONNECTOR
    # =====================================================
    def setRelation(self):
        """Set the relation beetween object from guide to rig"""

        for i, name in enumerate(self.hinge_names):
            self.relatives[name] = self.fk_ctl[i]
            self.controlRelatives[name] = self.fk_ctl[i]
            self.jointRelatives[name] = i
            self.aliasRelatives[name] = i

    def connect_standard(self):
        """standard connection definition for the component"""
        self.parent.addChild(self.root)

        # A foot on the ground stays on the ground when the hips move, so
        # unless spaces are listed for it the IK control is taken out from
        # under the component - which goes where the hips go - and put
        # under the global control. The hinges stay behind with the hips,
        # and that is the leg working.
        if self.settings["ikrefarray"]:
            self.connectRef(self.settings["ikrefarray"], self.ik_cns)
        elif self.settings.get("ikGlobal", True):
            self.rig.global_ctl.addChild(self.ik_cns)


##########################################################
# HELPERS
##########################################################


def parse_axes(text, count):
    """The hinge axis of every joint, out of the `axes` setting.

    The setting is a list like "x,x,z,z,z,x". Anything that is not one of the
    three letters is skipped, and a list that runs out is padded with "z".
    """

    axes = [c for c in str(text).lower() if c in AXES]
    axes += ["z"] * (count - len(axes))

    return axes[:count]


def _axis(m, i):
    """Axis `i` of a matrix, as a unit vector."""
    return datatypes.Vector(m[i][0], m[i][1], m[i][2]).normal()


def _turn(vector, axis, angle):
    """A vector turned around an axis by an angle in radians."""
    v = om.MVector(*vector).rotateBy(om.MQuaternion(angle, om.MVector(*axis)))
    return datatypes.Vector(v.x, v.y, v.z)


def _bone_matrix(direction, normal, position):
    """The frame of a bone: X down it, Z as near the normal as that lets."""

    x = direction.normal()
    z = (normal - x * (normal * x)).normal()
    y = z ^ x

    m = datatypes.Matrix()
    for i, v in enumerate((x, y, z)):
        m[i] = [v[0], v[1], v[2], 0.0]
    m[3] = [position[0], position[1], position[2], 1.0]

    return m


def _rows(x, y, z):
    """Three vectors as the rows of a rotation matrix."""
    return om.MMatrix((x.x, x.y, x.z, 0,
                       y.x, y.y, y.z, 0,
                       z.x, z.y, z.z, 0,
                       0, 0, 0, 1))


def _flat(m):
    """A pymel matrix as the sixteen numbers of it."""
    return [v for row in m for v in row]


def _pm_matrix(m):
    """An API matrix as a pymel one."""
    return datatypes.Matrix([[m[r * 4 + c] for c in range(4)]
                             for r in range(4)])


def _rotation_only(m):
    """A matrix with its translation taken out."""
    out = om.MMatrix(m)
    for i in (12, 13, 14):
        out[i] = 0.0
    return out


def _frame(m):
    """A guide matrix as a clean frame: unit axes, no scale, right handed.

    The guide can be scaled, and a mirrored guide is left handed. A left
    handed frame is negated on all three axes: turning around `-axis` by the
    same angle is the mirror image of the turn on the other side, so both
    legs answer the same values with mirrored poses.
    """

    rows = [datatypes.Vector(m[i][0], m[i][1], m[i][2]) for i in range(3)]

    x = rows[0].normal()
    y = rows[1] - x * (rows[1] * x)
    y = y.normal()
    z = x ^ y

    if z * rows[2] < 0:
        x, y, z = -x, -y, x ^ y

    out = datatypes.Matrix()
    for i, v in enumerate((x, y, z)):
        out[i] = [v[0], v[1], v[2], 0.0]
    out[3] = [m[3][0], m[3][1], m[3][2], 1.0]

    return out
