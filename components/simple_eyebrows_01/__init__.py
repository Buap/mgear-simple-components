"""Component Simple Eyebrows 01 module.

Rebuild of the "eyebrows" setup as a Shifter component.

Rig logic
---------
Each brow has three main controls, inner / mid / outer, and two shift
controls sitting between them. The shift points are parent constrained
between a target under their end control and one under the mid control, so
they blend between the two automatically, rotation included::

    brows_npo
      +- browL_npo / browL_ctl             moves the whole left brow
      |    +- innerL_npo / innerL_ctl      -> innerL joint
      |    |    +- shiftInL_tgtA
      |    +- midL_npo / midL_slide_npo / midL_ctl   -> midL joint
      |    |    +- shiftInL_tgtB, shiftOutL_tgtB
      |    +- outerL_npo / outerL_ctl      -> outerL joint
      |    |    +- shiftOutL_tgtA
      |    +- shiftInL_npo <- parentCns(shiftInL_tgtA, shiftInL_tgtB)
      |         +- shiftInL_ctl            -> shiftInL joint
      +- browR_npo / browR_ctl ...
      +- center_npo <- parentCns(innerL_ctl, innerR_ctl)
           +- center_ctl                   -> center joint, between the brows

In the source rig the placement locators are the "tuner" nodes, which live
next to the rig and drive the control groups. Here that job belongs to the
guide: every tuner is a guide locator.

The source rig's per point `push` channel is gone: every control translates
on its own Z, which is the same move, done by hand where the animator is
already working.
"""

import pymel.core as pm
from pymel.core import datatypes

from mgear.shifter import component

from mgear.core import attribute, transform, primitive


# main points, each with its own control
MAIN = ("innerL", "midL", "outerL", "innerR", "midR", "outerR")

# shift points, blended between an end point and the mid point of the brow
# name: (end point, mid point)
SHIFT = {
    "shiftInL": ("innerL", "midL"),
    "shiftOutL": ("outerL", "midL"),
    "shiftInR": ("innerR", "midR"),
    "shiftOutR": ("outerR", "midR"),
}

# the point between the two brows, it has no guide locator: its group rides
# the midpoint of the two inner points and its control adds an offset on top
CENTER = "center"

# joint order
POINTS = ("innerL", "midL", "outerL", "shiftInL", "shiftOutL",
          "innerR", "midR", "outerR", "shiftInR", "shiftOutR",
          CENTER)

# guide locators, everything but the derived center point
LOCATORS = tuple(p for p in POINTS if p != CENTER)

# each brow, inner to outer
BROW = {"L": ("innerL", "shiftInL", "midL", "shiftOutL", "outerL"),
        "R": ("innerR", "shiftInR", "midR", "shiftOutR", "outerR")}

# Every control is a sphere. They are told apart by size and color: the main
# points are a step above the shift points, and the brow master is set apart
# by its color and by the shape offset below rather than by its size.
# Radii are a fraction of the spacing between two neighbour points, so the
# controls stay readable whatever scale the guide is drawn at.
SIZE_MASTER = 1.1
SIZE_MAIN = 0.99
SIZE_SHIFT = 0.66

# The master pivot belongs in the middle of the brow, so rotating it turns
# the brow around its own center. Its shape would swallow the point controls
# there, so only the shape is lifted clear above the brow.
MASTER_SHAPE_OFFSET = 1.5

# maya color indices
COLOR_MASTER = 17   # yellow
COLOR_MAIN = 18     # light blue
COLOR_SHIFT = 20    # pink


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

        self.c_pos = self.guide.pos["root"]
        self.loc_pos = {name: self.guide.pos[name] for name in LOCATORS}

        # control sizes follow the guide layout, not the module size, so a
        # tightly drawn brow gets small controls and a wide one big ones
        gaps = []
        for points in BROW.values():
            for a, b in zip(points, points[1:]):
                gaps.append((self.loc_pos[b] - self.loc_pos[a]).length())
        spacing = sum(gaps) / len(gaps) if gaps else self.size
        self.ctl_size = max(spacing, 1e-4) * self.settings["ctlSize"]

        # ---------------------------------------------- brow frame
        # The module frame follows the guide root orientation: the root's Z
        # is the "forward" the controls move along to pop the brow out of
        # the face. It is not derived from the locator spread, so an
        # asymmetric or arched brow does not tilt the whole module.
        root_m = self.guide.tra["root"]
        root_x = datatypes.Vector(root_m[0][0], root_m[0][1], root_m[0][2])
        root_y = datatypes.Vector(root_m[1][0], root_m[1][1], root_m[1][2])
        m_rot = transform.getRotationFromAxis(root_x, root_y, "xy", False)
        self.center_m = transform.setMatrixPosition(m_rot, self.c_pos)

        self.brows_npo = primitive.addTransform(
            self.root, self.getName("brows_npo"), self.center_m)

        # ---------------------------------------------- build
        self.ctl_npo = {}
        self.slide_npo = {}
        self.ctl = {}
        self.jnt_ref = {}
        self.target = {}
        self.brow_npo = {}
        self.brow_ctl = {}

        for side in BROW:
            self._add_brow_master(side)
        for name in MAIN:
            self._add_main(name)
        for name in SHIFT:
            self._add_shift(name)
        self._add_center()

        # ---------------------------------------------- joints
        for name in POINTS:
            self.jnt_pos.append(
                [self.jnt_ref[name], name, "parent_relative_jnt"])

    # -----------------------------------------------------
    def _point_matrix(self, name):
        """Control matrix for a brow point.

        By default every control inherits the orientation of its own guide
        locator, so an arched brow keeps its controls tangent to the arch
        and their translate Z pushes them out of the face. Only the clean
        rotation is taken, the locator scale is ignored. Turn
        useLocatorOrientation off to force every control to the module frame.
        """
        if self.settings["useLocatorOrientation"]:
            m = self.guide.tra[name]
            x = datatypes.Vector(m[0][0], m[0][1], m[0][2])
            y = datatypes.Vector(m[1][0], m[1][1], m[1][2])
            rot = transform.getRotationFromAxis(x, y, "xy", False)
            return transform.setMatrixPosition(rot, self.loc_pos[name])
        return transform.setMatrixPosition(self.center_m, self.loc_pos[name])

    def _add_brow_master(self, side):
        """Control that carries one whole brow.

        It sits on the middle of its own brow and keeps the module frame,
        so it stays predictable even when the point controls are tilted by
        their locators.
        """
        points = BROW[side]
        pos = sum((self.loc_pos[n] for n in points[1:]),
                  self.loc_pos[points[0]]) / float(len(points))
        m = transform.setMatrixPosition(self.center_m, pos)

        name = "brow" + side

        self.brow_npo[side] = primitive.addTransform(
            self.brows_npo, self.getName(name + "_npo"), m)

        self.brow_ctl[side] = self.addCtl(
            self.brow_npo[side],
            name + "_ctl",
            m,
            COLOR_MASTER,
            "sphere",
            w=SIZE_MASTER * self.ctl_size,
            po=datatypes.Vector(
                [0, MASTER_SHAPE_OFFSET * self.ctl_size, 0]),
            tp=self.parentCtlTag,
            mirrorConf=self._mirror_conf(name))

        self._set_channels(self.brow_ctl[side])

    def _add_main(self, name):
        """Main control and the shift targets under it."""

        m = self._point_matrix(name)
        master = self.brow_ctl[name[-1]]

        self.ctl_npo[name] = primitive.addTransform(
            master, self.getName(name + "_npo"), m)

        # the mid control slides with the average of the two end controls,
        # sideways always and in height by the midSlideY weight, so the brow
        # keeps its shape when the ends are pulled
        parent = self.ctl_npo[name]
        if name.startswith("mid") and self.settings["midSlide"]:
            self.slide_npo[name] = primitive.addTransform(
                parent, self.getName(name + "_slide_npo"), m)
            parent = self.slide_npo[name]

        self.ctl[name] = self.addCtl(
            parent,
            name + "_ctl",
            m,
            COLOR_MAIN,
            "sphere",
            w=SIZE_MAIN * self.ctl_size,
            tp=master,
            guide_loc_ref=name,
            mirrorConf=self._mirror_conf(name))

        self._set_channels(self.ctl[name])
        self.jnt_ref[name] = self.ctl[name]

        # targets for the shift points this control influences
        for shift_name, (end, mid) in SHIFT.items():
            if name not in (end, mid):
                continue
            tag = "A" if name == end else "B"
            self.target[(shift_name, tag)] = primitive.addTransform(
                self.ctl[name],
                self.getName(shift_name + "_tgt" + tag),
                self._point_matrix(shift_name))

    def _add_shift(self, name):
        """Shift control, blended between its end and mid neighbours."""

        m = self._point_matrix(name)
        master = self.brow_ctl[name[-1]]

        self.ctl_npo[name] = primitive.addTransform(
            master, self.getName(name + "_npo"), m)

        self.ctl[name] = self.addCtl(
            self.ctl_npo[name],
            name + "_ctl",
            m,
            COLOR_SHIFT,
            "sphere",
            w=SIZE_SHIFT * self.ctl_size,
            tp=master,
            guide_loc_ref=name,
            mirrorConf=self._mirror_conf(name))

        self._set_channels(self.ctl[name])
        self.jnt_ref[name] = self.ctl[name]

    def _add_center(self):
        """The point between the two brows.

        Its group rides the midpoint of the two inner controls, and the
        control under it adds the animator's own offset on top, so the
        center joint follows the brows and can still be posed by hand.
        """

        pos = (self.loc_pos["innerL"] + self.loc_pos["innerR"]) * 0.5
        m = transform.setMatrixPosition(self.center_m, pos)

        self.ctl_npo[CENTER] = primitive.addTransform(
            self.brows_npo, self.getName(CENTER + "_npo"), m)

        self.ctl[CENTER] = self.addCtl(
            self.ctl_npo[CENTER],
            CENTER + "_ctl",
            m,
            COLOR_MAIN,
            "sphere",
            w=SIZE_SHIFT * self.ctl_size,
            tp=self.parentCtlTag,
            mirrorConf=[1, 0, 0, 0, 1, 1, 0, 0, 0])

        self._set_channels(self.ctl[CENTER])
        self.jnt_ref[CENTER] = self.ctl[CENTER]

    def _set_channels(self, ctl):
        """Brow controls translate on every axis and rotate.

        The source rig only opened translate X and Y and put the depth on a
        separate push channel. Here translate Z is the push: it moves the
        control along its own Z, which for a control tangent to the brow is
        straight out of the face. Scale stays locked, the brow points are
        driven by position and orientation only.
        """
        attribute.setKeyableAttributes(
            ctl, ["tx", "ty", "tz", "rx", "ry", "rz"])

    def _mirror_conf(self, name):
        """Mirror config so mGear's flip/mirror pose tools know what to negate.

        All the controls share the module frame, they are not negated on the
        right side, so a mirrored pose needs tx, ry and rz inverted.
        """
        if name.endswith("R"):
            return [1, 0, 0, 0, 1, 1, 0, 0, 0]
        return [0, 0, 0, 0, 0, 0, 0, 0, 0]

    # =====================================================
    # ATTRIBUTES
    # =====================================================
    def addAttributes(self):
        """Create the anim and setup rig attributes for the component"""

        # every channel of this component lives on the controls themselves,
        # there is nothing to put on the ui host
        return

    # =====================================================
    # OPERATORS
    # =====================================================
    def addOperators(self):
        """Create operators and set the relations for the component rig"""

        self._shift_operators()
        self._slide_operators()
        self._center_operators()

    # -----------------------------------------------------
    def _shift_operators(self):
        """Blend each shift control between its two neighbours."""

        bias = self.settings["shiftBias"]

        for name in SHIFT:
            tgt_end = self.target[(name, "A")]
            tgt_mid = self.target[(name, "B")]

            cns = pm.parentConstraint(
                tgt_end, tgt_mid, self.ctl_npo[name], maintainOffset=False)
            cns.interpType.set(2)

            weights = pm.parentConstraint(cns, q=True, weightAliasList=True)
            targets = pm.parentConstraint(cns, q=True, targetList=True)
            for target, weight in zip(targets, weights):
                if target == tgt_end:
                    weight.set(1.0 - bias)
                else:
                    weight.set(bias)

    # -----------------------------------------------------
    def _slide_operators(self):
        """Slide the mid control with the average of the two end controls.

        Sideways the mid point follows the ends fully, like in the source
        rig, so the brow keeps its spacing when the ends are pulled apart or
        together. Height follows the same average scaled by the guide's
        `midSlideY` weight: 0 leaves the height to the animator, 1 makes the
        mid point ride the ends as tightly as it does sideways. The weight
        lives on the multiplier node, so it can still be tuned after a build.

        Depth is never taken, translate Z is the push and stays by hand.
        """
        if not self.settings["midSlide"]:
            return

        y_weight = self.settings["midSlideY"]

        for side in "LR":
            mid = "mid" + side
            inner = self.ctl["inner" + side]
            outer = self.ctl["outer" + side]

            avg = pm.createNode(
                "plusMinusAverage", n=self.getName(mid + "_slide"))
            avg.attr("operation").set(3)
            pm.connectAttr(inner.attr("translateX"), avg.attr("input1D[0]"))
            pm.connectAttr(outer.attr("translateX"), avg.attr("input1D[1]"))
            pm.connectAttr(avg.attr("output1D"),
                           self.slide_npo[mid].attr("translateX"))

            avg_y = pm.createNode(
                "plusMinusAverage", n=self.getName(mid + "_slideY"))
            avg_y.attr("operation").set(3)
            pm.connectAttr(inner.attr("translateY"), avg_y.attr("input1D[0]"))
            pm.connectAttr(outer.attr("translateY"), avg_y.attr("input1D[1]"))

            mul_y = pm.createNode(
                "multDoubleLinear", n=self.getName(mid + "_slideY_mul"))
            pm.connectAttr(avg_y.attr("output1D"), mul_y.attr("input1"))
            mul_y.attr("input2").set(y_weight)
            pm.connectAttr(mul_y.attr("output"),
                           self.slide_npo[mid].attr("translateY"))

    # -----------------------------------------------------
    def _center_operators(self):
        """Ride the center point on the midpoint of the two inner points."""

        cns = pm.parentConstraint(
            self.jnt_ref["innerL"],
            self.jnt_ref["innerR"],
            self.ctl_npo[CENTER],
            maintainOffset=False)
        cns.interpType.set(2)

    # =====================================================
    # CONNECTOR
    # =====================================================
    def setRelation(self):
        """Set the relation beetween object from guide to rig"""
        self.relatives["root"] = self.brows_npo
        self.controlRelatives["root"] = self.brow_ctl["L"]
        self.jointRelatives["root"] = 0
        self.aliasRelatives["root"] = "brows"

        for i, name in enumerate(POINTS):
            ctl = self.ctl.get(name, self.brows_npo)
            self.relatives[name] = ctl
            self.controlRelatives[name] = ctl
            self.jointRelatives[name] = i
            self.aliasRelatives[name] = name

    def connect_standard(self):
        """standard connection definition for the component"""
        self.parent.addChild(self.root)
