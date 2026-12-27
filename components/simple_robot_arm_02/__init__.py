"""Component Simple Robot Arm 02 module.

The arm of the robot on standard Maya nodes: an IK/FK chain of hinges, every
one of them turning around a single axis, with no plug-in behind it.

`simple_robot_arm_01` solves any chain of hinges and needs its own solver
node for it. This one knows what kind of arm it is, and that is what lets
Maya's own two bone IK do the work.

The arm
-------
The guide is a chain of locators, and each of them has a part to play::

    root      shoulder, the first hinge
    0_loc     shoulder, the second hinge. The upper arm starts here
    1_loc     shoulder, the third hinge: the roll of the upper arm
    2_loc     the elbow
    3_loc...  rolls along the forearm, as many as there are
    last      the end of the arm, the hand

A hinge keeps the full orientation of its guide locator and the `axes`
setting says which axis of it the hinge turns around, as in the first
component. What is asked on top of that is what makes it an arm:

  - the second hinge is square to the first and to the third
  - the third hinge turns around the upper arm, the line from the second
    hinge to the elbow
  - the elbow is square to the upper arm and to the forearm
  - the forearm rolls turn around the forearm, the line from the elbow to
    the end

The build checks all of it and says which one a guide breaks.

The IK
------
Three hinges at the shoulder turn the upper arm any way round, which makes
the arm from the second hinge on a two bone chain: upper arm, forearm, an
elbow that folds one way and a pole vector. So that is what is built - a
hidden chain of two plain joints with an `ikRPsolver` and a pole vector
constraint - and the hinges are read off it:

  - the elbow is the angle of the elbow of that chain
  - the orientation of its upper bone is split into the three shoulder
    hinges. Three turns about three axes are Euler angles, and a
    `decomposeMatrix` finds them once the matrix is handed to it in a frame
    where the hinge axes are the X, Y and Z of a rotate order. The first
    hinge of this robot leans ten degrees off square to the third; that is
    a constant turn about the second, taken off the answer again

One thing does not fit. The second hinge, where the two bone chain has to
start, does not sit on the axis of the first: turning the first hinge
carries it around on a small circle. Where the chain starts depends on the
answer. So the chain is solved a few times over, `PASSES` of them, each
starting from where the pass before says the second hinge is. Each pass
takes off most of what was left, and the last one drives the arm.

The layers
----------
As in the first component there is one chain, with the IK on a layer above
each FK control::

    fk<i>_npo -> fk<i>_ik -> fk<i>_ctl -> fk<i+1>_npo ...

    fk<i>_ik = (solved - fk) * blend

so the FK controls ride the arm in both modes. The forearm rolls are not
part of the solve - a roll does not move the hand - and their FK controls
simply work, whatever the blend.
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

# the hinge that is the elbow: three shoulder hinges come before it
ELBOW = 3

# How many times the two bone chain is solved. The first pass starts from
# where the second hinge rests, every other one from where the pass before
# puts it.
PASSES = 4

# the angle a straight arm is told to fold by, the preferred angle of the
# elbow of the two bone chain, in degrees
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

        self.free_tip = self.settings["tipRotation"]

        # ---------------------------------------------- the guide
        names = ["root"]
        while "%s_loc" % (len(names) - 1) in self.guide.tra:
            names.append("%s_loc" % (len(names) - 1))

        self.hinge_names = names[:-1]
        self.tip_name = names[-1]
        self.count = len(self.hinge_names)

        if self.count <= ELBOW:
            raise RuntimeError(
                "%s: an arm needs at least five guide elements - three "
                "shoulder hinges, the elbow and the end - and this guide "
                "has %s." % (self.fullName, len(names)))

        self.frames = [_frame(self.guide.tra[name]) for name in names]
        self.axes = parse_axes(self.settings["axes"], self.count)

        # the icons are sized off the bones, so the arm reads the same
        # whatever the guide was scaled to
        self.positions = [self.guide.pos[name] for name in names]
        lengths = [(self.positions[i + 1] - self.positions[i]).length()
                   for i in range(self.count)]
        self.bone = sum(lengths) / len(lengths)
        if self.bone < 1e-5:
            self.bone = self.size
        self.ctl_size = self.bone * self.settings["ctlSize"]

        self._measure()

        self._add_chain()
        self._add_tip()
        self._add_ik()
        self._add_solver()

        # ---------------------------------------------- joints
        for i, ctl in enumerate(self.fk_ctl):
            self.jnt_pos.append([ctl, i])
        self.jnt_pos.append([self.tip_ref, "tip"])

    # -----------------------------------------------------
    def _measure(self):
        """What the guide says about the arm, and whether it is one."""

        # the axis every hinge turns around, in world
        self.hinge = [_axis(frame, AXES.index(axis))
                      for frame, axis in zip(self.frames, self.axes)]

        self.shoulder = self.positions[1]
        self.elbow = self.positions[ELBOW]
        self.end = self.positions[-1]

        upper = self.elbow - self.shoulder
        fore = self.end - self.elbow
        self.upper_length = upper.length()
        self.fore_length = fore.length()

        if self.upper_length < 1e-5 or self.fore_length < 1e-5:
            raise RuntimeError(
                "%s: the upper arm or the forearm has no length. The "
                "second hinge, the elbow and the end of the arm have to be "
                "three different places." % self.fullName)

        self.upper_dir = upper.normal()
        self.fore_dir = fore.normal()

        # ---------------------------------------------- is it an arm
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
              "the third hinge does not turn around the upper arm")
        square(self.hinge[ELBOW], self.upper_dir,
               "the elbow is not square to the upper arm")
        square(self.hinge[ELBOW], self.fore_dir,
               "the elbow is not square to the forearm")
        for i in range(ELBOW + 1, self.count):
            along(self.hinge[i], self.fore_dir,
                  "hinge %s does not turn around the forearm" % i)

        if abs(self.hinge[0] * self.hinge[2]) > math.cos(math.radians(5.0)):
            raise RuntimeError(
                "%s: the first and the third shoulder hinge turn around "
                "the same line, so the shoulder has two axes and not "
                "three. Check the hinge axes in the settings."
                % self.fullName)

        if complaints:
            pm.displayWarning(
                "%s: this guide is not the arm the component is made for, "
                "and the IK will miss by as much: %s. Check the hinge axes "
                "in the settings." % (self.fullName, "; ".join(complaints)))

        # ---------------------------------------------- which way it folds
        # how far the guide has the elbow folded, around its own hinge
        self.fold = math.atan2(
            (self.upper_dir ^ self.fore_dir) * self.hinge[ELBOW],
            self.upper_dir * self.fore_dir)
        self.is_straight = abs(self.fold) < math.radians(0.5)

        side = int(self.settings["elbowSide"])
        if side == 1:
            self.fold_sign = 1.0
        elif side == 2:
            self.fold_sign = -1.0
        elif not self.is_straight:
            self.fold_sign = 1.0 if self.fold > 0.0 else -1.0
        else:
            self.fold_sign = 1.0
            pm.displayWarning(
                "%s: the guide is drawn with the elbow straight and the "
                "side it folds to is left on Auto, so the positive turn of "
                "the elbow hinge is taken. Set it in the component "
                "settings if the arm folds the wrong way." % self.fullName)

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

        # The elbow folds one way only: it stops where the arm is stretched
        # out. The IK cannot fold it back either, a two bone chain never
        # does, so this is the FK control being held to the same rule.
        if self.settings["elbowLimit"]:
            straight = -self.fold
            if self.fold_sign > 0.0:
                limit = (min(straight, 0.0), straight + math.pi)
            else:
                limit = (straight - math.pi, max(straight, 0.0))

            axis = self.axes[ELBOW]
            pm.transformLimits(
                self.fk_ctl[ELBOW],
                **{"r" + axis: [math.degrees(v) for v in limit],
                   "er" + axis: (True, True)})

    # -----------------------------------------------------
    def _add_tip(self):
        """The end of the arm, the hand.

        It is not a hinge. Either it is free to turn any way - then it has
        its own control and follows the orientation of the IK one - or it is
        rigid, and just marks where the arm ends.
        """

        m = self.frames[-1]

        self.tip_npo = primitive.addTransform(
            self.fk_ctl[-1], self.getName("tip_npo"), m)

        self.tip_ik = None
        self.tip_ctl = None
        parent = self.tip_npo

        if self.free_tip:
            self.tip_ik = primitive.addTransform(
                self.tip_npo, self.getName("tip_ik"), m)

            self.tip_ctl = self.addCtl(
                self.tip_ik,
                "tip_ctl",
                m,
                self.color_fk,
                "sphere",
                w=self.ctl_size * 0.6,
                tp=self.fk_ctl[-1],
                guide_loc_ref=self.tip_name)

            attribute.setKeyableAttributes(
                self.tip_ctl, ["ro", "rx", "ry", "rz"])

            parent = self.tip_ctl

        self.tip_ref = primitive.addTransform(
            parent, self.getName("tip_ref"), m)

    # -----------------------------------------------------
    def _add_ik(self):
        """The IK control on the end of the arm, and the pole vector."""

        m = self.frames[-1]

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

        if self.free_tip:
            attribute.setKeyableAttributes(
                self.ik_ctl, ["tx", "ty", "tz", "ro", "rx", "ry", "rz"])
        else:
            # nothing would follow its rotation
            attribute.setKeyableAttributes(self.ik_ctl, ["tx", "ty", "tz"])

        # The frame of a mirrored guide is negated on all three axes (see
        # `_frame`): the same rotation values then give the mirrored pose,
        # and it is the translation that has to be flipped.
        attribute.setInvertMirror(self.ik_ctl, ["tx", "ty", "tz"])

        self.ik_ref = primitive.addTransform(
            self.ik_ctl, self.getName("ik_ref"), m)

        # ---------------------------------------------- pole vector
        # In the plane the arm folds in, on the side the elbow goes to: a
        # pole anywhere else would turn the arm the moment it is built. An
        # arm drawn straight has no elbow sticking out to show the side,
        # so it is folded the way it will fold to find it.
        fore = self.fore_dir
        if self.is_straight:
            fore = _turn(self.fore_dir, self.hinge[ELBOW],
                         self.fold_sign * math.radians(PREFERRED))

        line = (self.elbow + fore * self.fore_length
                - self.shoulder).normal()
        out = self.elbow - self.shoulder
        out = (out - line * (out * line)).normal()

        self.upv_cns = primitive.addTransformFromPos(
            self.root, self.getName("upv_cns"),
            self.elbow + out * self.bone * 2.5)

        self.upv_ctl = self.addCtl(
            self.upv_cns,
            "upv_ctl",
            transform.getTransform(self.upv_cns),
            self.color_ik,
            "diamond",
            w=self.ctl_size * 0.3,
            tp=self.parentCtlTag)

        attribute.setKeyableAttributes(self.upv_ctl, ["tx", "ty", "tz"])
        attribute.setInvertMirror(self.upv_ctl, ["tx"])

        # A line from the control to the elbow it steers. mGear has a curve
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
        # elbow hinge, so the chain folds around the very line the elbow
        # of the arm turns on
        upper_m = _bone_matrix(self.upper_dir, self.hinge[ELBOW],
                               self.shoulder)
        fore_m = _bone_matrix(self.fore_dir, self.hinge[ELBOW], self.elbow)
        end_m = transform.setMatrixPosition(fore_m, self.end)

        self.pass_pivot = []
        self.pass_chain = []
        self.pass_handle = []

        for k in range(PASSES):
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
                pivot, self.getName("ikPass%s_start" % k), self.shoulder)

            chain = []
            parent = start
            for name, m in (("upper", upper_m), ("fore", fore_m),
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
                self.ik_ref, self.getName("ikPass%s_ikh" % k), chain,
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

        left, right, lean, sign = self._shoulder_frame()

        solved = None
        for k in range(PASSES):
            solved = self._read_pass(k, left, right, lean, sign)

            # ... and the next pass starts from where this one has the
            # second hinge
            if k + 1 < PASSES:
                pm.connectAttr(
                    solved[0],
                    self.pass_pivot[k + 1].attr(
                        "rotate" + self.axes[0].upper()))

        # What the last pass found goes on the layer above each control,
        # less what the control itself already turns the hinge by - and
        # less what the pass finds at the build pose. That should be
        # nothing, and is a few thousandths of a degree: the solver has a
        # tolerance and a guide is never drawn to the last digit. Taken
        # off, the build pose is the guide pose exactly.
        for i in range(ELBOW + 1):
            channel = "rotate" + self.axes[i].upper()

            apart = pm.createNode(
                "plusMinusAverage", n=self.getName("ik%s_minusFk" % i))
            apart.attr("operation").set(2)
            pm.connectAttr(solved[i], apart.attr("input1D[0]"))
            pm.connectAttr(self.fk_ctl[i].attr(channel),
                           apart.attr("input1D[1]"))
            apart.attr("input1D[2]").set(solved[i].get())

            blended = pm.createNode(
                "multDoubleLinear", n=self.getName("ik%s_blend" % i))
            pm.connectAttr(apart.attr("output1D"), blended.attr("input1"))
            pm.connectAttr(self.blend_att, blended.attr("input2"))

            pm.connectAttr(blended.attr("output"),
                           self.fk_ik[i].attr(channel))

        if self.free_tip:
            self._tip_operators()

        # the two ends of the pole vector line
        shape = self.upv_line.getShape()
        for i, end in enumerate((self.upv_ctl, self.fk_ctl[ELBOW])):
            place = node.createDecomposeMatrixNode(end.attr("worldMatrix"))
            pm.rename(place, self.getName("visalRef%s_dm" % i))
            pm.connectAttr(place.attr("outputTranslate"),
                           shape.attr("controlPoints[%s]" % i))

        for shape in (self.ik_ctl.getShapes() + self.upv_ctl.getShapes()
                      + self.upv_line.getShapes()):
            pm.connectAttr(self.blend_att, shape.attr("visibility"))

    # -----------------------------------------------------
    def _shoulder_frame(self):
        """The constants that turn an orientation into three hinge angles.

        The upper bone of a two bone chain is turned from its rest by
        some rotation `D`, and the three shoulder hinges have to add up to
        the same: the third turned first, then the second, then the first,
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

        base = om.MMatrix(_flat(self.chain_org.getMatrix(worldSpace=True)))
        to_base = base.inverse()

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

        frame = om.MMatrix((gx.x, gx.y, gx.z, 0,
                            gy.x, gy.y, gy.z, 0,
                            gz.x, gz.y, gz.z, 0,
                            0, 0, 0, 1))

        rest = om.MMatrix(_flat(
            self.pass_chain[0][0].getMatrix(worldSpace=True))) * to_base
        rest = _rotation_only(rest)

        left = frame * om.MQuaternion(lean, a1).asMatrix() * rest.inverse()
        right = frame.transpose()

        return left, right, lean, sign

    # -----------------------------------------------------
    def _read_pass(self, k, left, right, lean, sign):
        """The four hinge angles one pass of the two bone chain gives.

        Returns:
            list of Attribute: the angle of the three shoulder hinges and
            of the elbow, in the order of the hinges.
        """

        upper, fore = self.pass_chain[k][0], self.pass_chain[k][1]

        turned = pm.createNode(
            "multMatrix", n=self.getName("ikPass%s_shoulder_mm" % k))
        turned.attr("matrixIn[0]").set(_pm_matrix(left), type="matrix")
        pm.connectAttr(upper.attr("worldMatrix"), turned.attr("matrixIn[1]"))
        pm.connectAttr(self.chain_org.attr("worldInverseMatrix"),
                       turned.attr("matrixIn[2]"))
        turned.attr("matrixIn[3]").set(_pm_matrix(right), type="matrix")

        euler = pm.createNode(
            "decomposeMatrix", n=self.getName("ikPass%s_shoulder_dm" % k))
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
                fore.attr("rotateZ")]

    # -----------------------------------------------------
    def _tip_operators(self):
        """The hand takes the orientation of the IK control.

        The rotation of the IK control is read in the frame the tip rests
        in, and blended in from nothing: with the blend on FK the layer is
        zero and the hand is the tip control alone.
        """

        local = node.createMultMatrixNode(
            self.ik_ref.attr("worldMatrix"),
            self.tip_npo.attr("worldInverseMatrix"))
        pm.rename(local, self.getName("tipIk_mm"))

        rotation = node.createDecomposeMatrixNode(local.attr("matrixSum"))
        pm.rename(rotation, self.getName("tipIk_dm"))

        blend = pm.createNode("pairBlend", n=self.getName("tipIk_pb"))
        # quaternion: the IK control can be turned any way round
        blend.attr("rotInterpolation").set(1)
        pm.connectAttr(rotation.attr("outputRotate"),
                       blend.attr("inRotate2"))
        pm.connectAttr(self.blend_att, blend.attr("weight"))
        pm.connectAttr(blend.attr("outRotate"), self.tip_ik.attr("rotate"))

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

        self.relatives[self.tip_name] = self.tip_ref
        self.controlRelatives[self.tip_name] = (
            self.tip_ctl or self.fk_ctl[-1])
        self.jointRelatives[self.tip_name] = self.count
        self.aliasRelatives[self.tip_name] = "tip"

    def connect_standard(self):
        """standard connection definition for the component"""
        self.parent.addChild(self.root)

        self.connectRef(self.settings["ikrefarray"], self.ik_cns)


##########################################################
# HELPERS
##########################################################


def parse_axes(text, count):
    """The hinge axis of every joint, out of the `axes` setting.

    The setting is a list like "x,x,y,z,y,y". Anything that is not one of the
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
    arms answer the same values with mirrored poses.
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
