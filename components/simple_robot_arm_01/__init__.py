"""Component Simple Robot Arm 01 module.

An IK/FK arm for a robot: a chain of hinges, every one of them turning around
a single axis and nothing else.

The chain
---------
The guide is a chain of locators. Each of them is a hinge, the last one is
the end of the arm::

    root, 0_loc ... (n-2)_loc     the hinges
    (n-1)_loc                     the tip, the hand

A hinge keeps the full orientation of its guide locator, and the `axes`
setting says which of the three axes of that frame it turns around. Nothing
is derived from the direction of the bones, so the joints come out oriented
the way the locators are - which is how a skeleton that already exists is
matched, see `guide.match_guide_to_joints`.

One chain, two layers
---------------------
There is no separate FK chain and IK chain to blend between. Every hinge is
one stack::

    fk<i>_npo        the rest frame of the hinge
      fk<i>_ik       what the IK adds, on the hinge axis
        fk<i>_ctl    the FK control, the hinge axis is its only open channel
          fk<i+1>_npo ...

The solver is handed the angles of the FK controls as the pose to start
from, and gives back the angles that put the tip on the IK control. What is
written on `fk<i>_ik` is the difference between the two, times the blend::

    hinge = fk + (solved - fk) * blend

which is the blend of FK and IK - but the controls ride the result, so they
always sit on the arm, in both modes.

It also makes the FK controls the handle on everything the IK leaves open. A
chain with more hinges than a position needs can reach the same point with
the elbow in different places, and the solver settles on the pose nearest to
the one it started from: turn an FK control with the blend on IK and the tip
stays on the IK control while the arm swings around it. A hinge that cannot
move the tip at all - a roll along the forearm - is not touched by the
solver, so its FK control simply works.

The elbow
---------
Two things keep it where an arm has it.

A limit: the hinge named as the elbow stops where the arm is stretched out,
so it folds one way only, like a human one. The solver is given the limit
and the FK control gets the same one, so neither mode can bend it back.

Which way it folds is read off the guide when the guide is drawn bent. A
guide drawn straight - and a robot is usually modelled that way - cannot say,
so the `elbowSide` setting does: towards the positive or the negative turn
of the elbow hinge.

A straight arm is also the one pose an IK solve cannot start from, so the
solver starts every solve with the elbow folded by `ELBOW_START` to that
side, the way a Maya IK chain has its preferred angle.

A pole vector: `upv_ctl`. The solver uses what room the chain has around the
goal to turn the arm about the line from the first hinge to the end, until
the plane the elbow folds in goes through that control. The plane is read
off the axis of the elbow hinge and not off where the elbow is, so it holds
on an arm that is stretched out as well, and the arm does not roll over as
it straightens. The control is built where the arm of the guide pose is
already turned to it. With the pole vector switched off the elbow is steered
by the FK controls, as described above.

The solver
----------
`simpleHingeIk`, a node from the plug-in that ships with the component in
`plugin/simpleHingeIk.py`. Maya's own solvers do not work on this kind of
chain: see the docstring of that file.
"""

import importlib.util
import math
import os

import maya.api.OpenMaya as om
import pymel.core as pm
from pymel.core import datatypes

from mgear.shifter import component

from mgear.core import attribute, icon, node, primitive, transform


AXES = "xyz"

# how the circle icon, which lies flat in XZ, has to be turned for its normal
# to run down each of the three axes: the ring then reads as the hinge
RING_ROTATION = {"x": datatypes.Vector(0, 0, math.pi * 0.5),
                 "y": datatypes.Vector(0, 0, 0),
                 "z": datatypes.Vector(math.pi * 0.5, 0, 0)}

# how far the elbow is folded when a solve starts, in degrees off straight
ELBOW_START = 30.0

PLUGIN = "simpleHingeIk"
PLUGIN_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                           "plugin", PLUGIN + ".py")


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

        self.frames = [_frame(self.guide.tra[name]) for name in names]
        self.axes = parse_axes(self.settings["axes"], self.count)

        # the icons are sized off the bones, so the arm reads the same
        # whatever the guide was scaled to
        positions = [self.guide.pos[name] for name in names]
        lengths = [(positions[i + 1] - positions[i]).length()
                   for i in range(self.count)]
        self.bone = sum(lengths) / len(lengths)
        if self.bone < 1e-5:
            self.bone = self.size
        self.ctl_size = self.bone * self.settings["ctlSize"]

        self.elbow = -1  # found in _add_elbow, once the chain is there
        self.use_pole = bool(self._setting("poleVector", True))
        self.limit_elbow = bool(self._setting("elbowLimit", True))

        self._add_chain()
        self._add_tip()
        self._add_ik()
        self._add_elbow()

        # ---------------------------------------------- joints
        for i, ctl in enumerate(self.fk_ctl):
            self.jnt_pos.append([ctl, i])
        self.jnt_pos.append([self.tip_ref, "tip"])

    # -----------------------------------------------------
    def _setting(self, name, default):
        """A setting, or its default on a guide older than the setting."""
        return self.settings.get(name, default)

    # -----------------------------------------------------
    def _add_chain(self):
        """The hinges: rest frame, IK layer and FK control of each."""

        # the space the solver works in. It never moves under the root, so
        # the rest matrices of the chain can be read off the scene.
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
        """The IK control, a box on the end of the arm."""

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

    # -----------------------------------------------------
    def _add_elbow(self):
        """The elbow: the limit that stops it folding back, and the pole."""

        self.elbow_limit = None
        self.elbow_start = None
        self.upv_ctl = None

        solver = solver_module()

        # the chain the way the solver will be given it
        rest = [_om_matrix(npo.attr("matrix").get()) for npo in self.fk_npo]
        tip = _om_matrix(self.tip_npo.attr("matrix").get())
        axes = [AXES.index(a) for a in self.axes]

        # The `elbow` setting names the hinge. Left on auto it is the one
        # that does the reaching, see `find_elbow` in the plug-in.
        self.elbow = int(self._setting("elbow", -1))
        if not 0 < self.elbow < self.count:
            self.elbow = solver.find_elbow(rest, axes, tip)
        if self.elbow < 1:
            return

        # ---------------------------------------------- which way it folds
        straight = solver.straight_angle(rest, axes, tip, self.elbow)
        is_straight = abs(straight) < math.radians(0.5)

        side = int(self._setting("elbowSide", 0))
        if side == 1:
            sign = 1.0
        elif side == 2:
            sign = -1.0
        elif not is_straight:
            # the guide is bent: the side its own pose is on
            sign = 1.0 if straight <= 0.0 else -1.0
        else:
            sign = 1.0
            pm.displayWarning(
                "%s: the guide is drawn with the elbow straight and the "
                "side it folds to is left on Auto, so the positive turn of "
                "the elbow hinge is taken. Set it in the component "
                "settings if the arm folds the wrong way." % self.fullName)

        self.elbow_start = straight + sign * math.radians(ELBOW_START)

        if self.limit_elbow:
            # The guide pose is zero and has to stay inside the limit. On a
            # guide drawn straight the stop comes out a hair to one side of
            # it or the other, which would nudge the build pose.
            if sign > 0.0:
                self.elbow_limit = (min(straight, 0.0), straight + math.pi)
            else:
                self.elbow_limit = (straight - math.pi, max(straight, 0.0))

            limit = [math.degrees(v) for v in self.elbow_limit]
            axis = self.axes[self.elbow]
            pm.transformLimits(
                self.fk_ctl[self.elbow],
                **{"r" + axis: limit, "er" + axis: (True, True)})

        if not self.use_pole:
            return

        # Where the pole goes, in the space of the chain: where the arm of
        # the guide pose is already turned to it, so that building the rig
        # does not move the arm.
        pos = solver.pole_position(
            rest, axes, tip, self.elbow, self.bone * 2.5, self.elbow_start)
        if pos is None:
            pm.displayWarning(
                "%s: the axis of the elbow hinge runs along the arm, so the "
                "pole vector has no side to be put on. Check the axis of "
                "the elbow hinge." % self.fullName)
            return

        pos = om.MPoint(pos) * _om_matrix(
            self.chain_org.getMatrix(worldSpace=True))
        pos = datatypes.Vector(pos.x, pos.y, pos.z)

        self.upv_cns = primitive.addTransformFromPos(
            self.root, self.getName("upv_cns"), pos)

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

        # a line from the control to the elbow it steers
        self.upv_line = icon.connection_display_curve(
            self.getName("visalRef"),
            [self.upv_ctl, self.fk_ctl[self.elbow]])

    # =====================================================
    # ATTRIBUTES
    # =====================================================
    def addAttributes(self):
        """Create the anim and setup rig attributes for the component"""

        self.blend_att = self.addAnimParam(
            "blend", "Fk/Ik Blend", "double", self.settings["blend"], 0, 1)

        # How far the tip is left from the IK control: zero while the goal is
        # within reach, and the reading of how far out of it otherwise. On
        # the control and not on the UI host: two arms sharing a host share
        # its channels, and this is a reading, not a setting.
        self.reach_att = attribute.addAttribute(
            self.ik_ctl, "outOfReach", "double", 0.0,
            niceName="Out Of Reach", keyable=False)
        self.reach_att.set(channelBox=True)

        if self.upv_ctl:
            self.pole_att = self.addAnimParam(
                "pole", "Ik Pole Vector", "bool", True)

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

        load_plugin()

        self.ik_node = pm.createNode(PLUGIN, n=self.getName("hingeIk"))

        # the goal, in the space the chain is described in
        goal = node.createMultMatrixNode(
            self.ik_ref.attr("worldMatrix"),
            self.chain_org.attr("worldInverseMatrix"))
        pm.connectAttr(goal.attr("matrixSum"), self.ik_node.attr("goal"))

        pm.connectAttr(self.blend_att, self.ik_node.attr("blend"))

        for i, axis in enumerate(self.axes):
            channel = "rotate" + axis.upper()

            pm.connectAttr(self.fk_npo[i].attr("matrix"),
                           self.ik_node.attr("rest[%s]" % i))
            self.ik_node.attr("axis[%s]" % i).set(AXES.index(axis))

            # the FK control is the pose the solve starts from, and what the
            # solver hands back goes on the layer right above it
            pm.connectAttr(self.fk_ctl[i].attr(channel),
                           self.ik_node.attr("seed[%s]" % i))
            pm.connectAttr(self.ik_node.attr("outOffset[%s]" % i),
                           self.fk_ik[i].attr(channel))

        pm.connectAttr(self.tip_npo.attr("matrix"), self.ik_node.attr("tip"))

        pm.connectAttr(self.ik_node.attr("outError"), self.reach_att)

        self.ik_node.attr("elbow").set(self.elbow)

        if self.elbow_start is not None:
            self.ik_node.attr("bend").set(math.degrees(self.elbow_start))
            self.ik_node.attr("useBend").set(True)

        if self.elbow_limit:
            i = self.elbow
            self.ik_node.attr("limited[%s]" % i).set(True)
            self.ik_node.attr("lower[%s]" % i).set(
                math.degrees(self.elbow_limit[0]))
            self.ik_node.attr("upper[%s]" % i).set(
                math.degrees(self.elbow_limit[1]))

        if self.upv_ctl:
            pole = node.createMultMatrixNode(
                self.upv_ctl.attr("worldMatrix"),
                self.chain_org.attr("worldInverseMatrix"))
            pm.connectAttr(pole.attr("matrixSum"), self.ik_node.attr("pole"))
            pm.connectAttr(self.pole_att, self.ik_node.attr("usePole"))

            for shape in self.upv_ctl.getShapes() + self.upv_line.getShapes():
                pm.connectAttr(self.blend_att, shape.attr("visibility"))

        if self.free_tip:
            self._tip_operators()

        for shape in self.ik_ctl.getShapes():
            pm.connectAttr(self.blend_att, shape.attr("visibility"))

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


def load_plugin():
    """Make sure the solver plug-in is loaded.

    By name first, so a copy on MAYA_PLUG_IN_PATH is the one that gets
    written into the scene; the file next to this module otherwise.
    """

    if pm.pluginInfo(PLUGIN, query=True, loaded=True):
        return

    try:
        pm.loadPlugin(PLUGIN, quiet=True)
    except RuntimeError:
        pm.loadPlugin(PLUGIN_PATH, quiet=True)


def solver_module():
    """The plug-in file as a module, for the maths in it.

    The build needs two answers the solver already knows how to get: where
    the elbow is straight, and where a pole vector leaves the guide pose
    alone.
    """

    spec = importlib.util.spec_from_file_location(
        "_simple_robot_arm_solver", PLUGIN_PATH)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)

    return module


def _om_matrix(m):
    """A pymel matrix as an API one."""
    return om.MMatrix([v for row in m for v in row])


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
