"""Component Simple Ribbon 01 module.

Shifter rebuild of the ribbon module of the reference rig: a nurbs ribbon
stretched between two controls, a row of joints riding its surface, an
optional bezier layer that bends it by hand, and volume preservation that
squashes the joints when the ribbon is pulled.

The layers
----------
Three of them, stacked::

    driver controls   root_ctl, mid<i>_ctl .. , tip_ctl
      -> driver joints, flat, matrix driven by the controls
        -> skin the ribbon surface, linear weights along its length

    bezier layer      a bezier curve with one anchor per driver
      -> clusters on its inner points
        -> a wire deformer bends a copy of the surface
          -> that copy is a blend shape target of the surface itself,
             read BEFORE the skin, so the bend is local and the skin
             carries it wherever the driver controls take the ribbon

    driven joints     one pointOnSurfaceInfo per joint, at u = (i + .5) / n
      -> a matrix built out of the surface frame
        -> the joint rides the deformed surface

The frame of a driven joint is `+Y` along the ribbon (the u tangent), `+Z`
its normal and `+X` across the width, so a positive rotation of a driver
control turns the joints the same way it turns the surface. The reference rig
builds that matrix out of one cross product and ends up with a left handed
frame (its `+Z` is the negated surface normal and the decomposed scale is
`1, 1, -1`); it gets away with it because only translate and rotate are
connected. Here the second axis is crossed as well, so the frame is right
handed and the same rotations come out of it.

Volume preservation
-------------------
`arcLengthDimension` measures the surface, the length is divided by the rest
length (times the module scale, so a scaled rig does not squash on its own),
and the joints get `1 / stretch` on the two axes across the ribbon::

    manualVolume     a constant added to 1, squash by hand
    autoVolume       0 = manual only, 1 = full automatic squash
    gradualVolume    0 = every joint squashes the same, 1 = the middle of
                     the ribbon takes it and the ends stay put
    gradualIntensity how deep the middle goes
    gradualSpread    where along the ribbon the deepest point sits

The gradual falloff runs on `f = 1 - |2p - 1|`, `p` the position of the joint
along the ribbon: 0 at both ends, 1 in the middle. It feeds a remap that goes
from 1 (no squash) to `volume ** 2` (twice the squash of the uniform mode, in
log terms) with a spline knot at `(gradualSpread, gradualIntensity)` shaping
everything between. The ribbon only uses the first half of that curve, so the
knot has a say over every joint, the deepest one included.
"""

import pymel.core as pm
from pymel.core import datatypes

from mgear.shifter import component

from mgear.core import (applyop, attribute, icon, node, primitive, transform,
                        vector)


# Channels the mirror tools have to negate to get a symmetrical pose.
#
# The ribbon is not built with `negate`, so a mirrored component keeps real
# geometry running from its root to its tip. Its frame is then the mirror of
# the left one with the normal axis flipped back, which is the only way a
# mirrored frame stays right handed. Working that through: the aim axis and
# the width axis mirror on their own, the normal does not, so translation
# flips in Z and rotation flips around X and Y.
MIRROR_CHANNELS = ["tz", "rx", "ry"]


# the bezier curve of the reference rig: one anchor per driver control, two
# tangents between every pair of anchors, so `3 * anchors - 2` points
def _bezier_points(anchors):
    return 3 * anchors - 2


# a cubic curve with this many spans, clamped at both ends, puts its points
# at these parameters. The reference ribbon (5 spans over a length of 26)
# lands on 0, 1.733, 5.2, 10.4, 15.6, 20.8, 24.267, 26, which is what this
# returns.
def _greville(spans, degree=3):
    knots = ([0.0] * degree + [float(i) for i in range(spans + 1)]
             + [float(spans)] * degree)
    out = []
    for i in range(spans + degree):
        out.append(sum(knots[i + 1:i + 1 + degree]) / float(degree))
    return [g / float(spans) for g in out]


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

        self.n_driven = max(int(self.settings["driven"]), 1)
        self.n_mid = max(int(self.settings["midCtls"]), 0)
        self.n_driver = self.n_mid + 2
        self.use_bezier = self.settings["bezier"]

        self.ctl_size = self.size * self.settings["ctlSize"]
        self.width = self.size * self.settings["ribbonWidth"]
        self.length = vector.getDistance(self.guide.pos["root"],
                                         self.guide.pos["tip"])

        # the frame of the ribbon. +Y runs from the root to the tip, +Z is
        # the normal of the blade, +X crosses the width.
        #
        # No negate here, unlike a limb: the surface is real geometry and has
        # to run from the root to the tip on both sides. A mirrored ribbon is
        # mirrored by its guide, and the controls invert their translation
        # channels the usual way.
        self.normal = self.guide.blades["blade"].z * -1
        self.frame = transform.getTransformLookingAt(
            self.guide.pos["root"], self.guide.pos["tip"], self.normal,
            "yz", False)

        self.origin = _matrix_pos(self.frame)
        self.axis_x = _matrix_axis(self.frame, 0)
        self.axis_y = _matrix_axis(self.frame, 1)
        self.axis_z = _matrix_axis(self.frame, 2)

        # everything that is deformed lives in one group that does not
        # inherit the component transform: the driver joints already carry
        # the module wherever it goes, so a surface that moved with the
        # component too would be transformed twice.
        self.deform_grp = primitive.addTransform(
            self.root, self.getName("ribbon_grp"))
        self.deform_grp.attr("inheritsTransform").set(False)
        for att in ("translate", "rotate", "shear"):
            self.deform_grp.attr(att).set(0, 0, 0)
        self.deform_grp.attr("scale").set(1, 1, 1)
        self.deform_grp.attr("visibility").set(False)

        self._add_controls()
        self._add_driver_joints()
        self._add_surface()
        if self.use_bezier:
            self._add_bezier()
        self._add_driven()

    # -----------------------------------------------------
    def point(self, u, x=0.0, z=0.0):
        """A world position on the ribbon.

        Args:
            u (float): 0 at the root, 1 at the tip.
            x (float): offset across the width.
            z (float): offset along the normal.
        """
        return (self.origin
                + self.axis_y * (u * self.length)
                + self.axis_x * x
                + self.axis_z * z)

    # -----------------------------------------------------
    def _add_controls(self):
        """The driver controls: root, the mid ones, and the tip.

        All of them are siblings under one group, the way the reference rig
        keeps them in its `ctrls_grp`: every end of the ribbon is driven on
        its own, and the root control bends its end instead of carrying the
        whole module. What moves the module as a whole is its parent, which
        is the `input_root_grp` matrix in the reference rig and the component
        this one is hooked to here.
        """

        self.ctl_grp = primitive.addTransform(
            self.root, self.getName("ctl_grp"), self.frame)

        self.driver_ctl = []
        self.driver_npo = []

        parent = self.ctl_grp
        tag = self.parentCtlTag

        for i in range(self.n_driver):
            u = float(i) / (self.n_driver - 1)
            name, color, icon_shape, ref = self._driver_naming(i)

            m = transform.setMatrixPosition(self.frame, self.point(u))

            npo = primitive.addTransform(
                parent, self.getName(name + "_npo"), m)

            ctl = self.addCtl(
                npo,
                name + "_ctl",
                m,
                color,
                icon_shape,
                w=self.width * 2.0 * self.settings["ctlSize"],
                h=self.width * 2.0 * self.settings["ctlSize"],
                d=self.width * 2.0 * self.settings["ctlSize"],
                ro=datatypes.Vector([1.5708, 0, 0]),
                degree=3,
                tp=tag,
                guide_loc_ref=ref)

            attribute.setKeyableAttributes(ctl)
            attribute.setInvertMirror(ctl, MIRROR_CHANNELS)

            self.driver_npo.append(npo)
            self.driver_ctl.append(ctl)

            # the root is only the pick walk parent of the rest: their
            # transforms stay independent of it
            if i == 0:
                tag = ctl

        # two locators one unit apart, so the volume network can tell how
        # much the module itself is scaled and not squash because of it
        scale_grp = primitive.addTransform(
            self.driver_ctl[0], self.getName("moduleScale_grp"), self.frame)
        scale_grp.attr("visibility").set(False)

        self.scale_loc = []
        for name, offset in (("moduleScaleA", 0.0), ("moduleScaleB", 1.0)):
            loc = primitive.addTransform(
                scale_grp, self.getName(name + "_loc"),
                transform.setMatrixPosition(
                    self.frame, self.origin + self.axis_y * offset))
            self.scale_loc.append(loc)

    # -----------------------------------------------------
    def _driver_naming(self, i):
        """Name, color, icon and guide locator of driver control `i`."""

        if i == 0:
            return "root", self.color_ik, "cube", "root"
        if i == self.n_driver - 1:
            return "tip", self.color_ik, "cube", "tip"
        return "mid%s" % (i - 1), self.color_fk, "circle", None

    # -----------------------------------------------------
    def _add_driver_joints(self):
        """One joint per driver control, flat, driven by matrix.

        Flat and not a chain: they only skin the ribbon surface, and a chain
        would make every one of them carry the ones before it.
        """

        self.driver_grp = primitive.addTransform(
            self.root, self.getName("driver_grp"))
        self.driver_grp.attr("visibility").set(False)

        self.driver_jnt = []
        for i, ctl in enumerate(self.driver_ctl):
            u = float(i) / (self.n_driver - 1)
            m = transform.setMatrixPosition(self.frame, self.point(u))

            jnt = primitive.addJoint(
                self.driver_grp, self.getName("driver%s_jnt" % i), m)
            jnt.attr("drawStyle").set(2)

            node.createMultMatrixNode(
                ctl.attr("worldMatrix"), jnt.attr("parentInverseMatrix"),
                jnt, "rt")

            self.driver_jnt.append(jnt)

    # -----------------------------------------------------
    def _add_surface(self):
        """The ribbon itself, and the skin that binds it to the drivers."""

        spans = self.settings["surfaceSpans"]
        if spans < 1:
            spans = max(self.n_driver - 1, 1)

        u_pos = _greville(spans)
        v_pos = _greville(1)

        points = []
        for u in u_pos:
            for v in v_pos:
                points.append(self.point(u, (v - 0.5) * self.width))

        knots_u = ([0.0, 0.0]
                   + [float(i) / spans for i in range(spans + 1)]
                   + [1.0, 1.0])
        knots_v = [0.0, 0.0, 0.0, 1.0, 1.0, 1.0]

        self.surface = _transform_of(pm.surface(
            du=3, dv=3, ku=knots_u, kv=knots_v,
            p=[list(p) for p in points],
            n=self.getName("ribbon_srf")))
        _reparent(self.deform_grp, self.surface)
        transform.resetTransform(self.surface)

        # the bezier layer writes into the surface before the skin, so it
        # has to exist first: it is built by _add_bezier and blended in
        # there. Here we only bind the drivers.
        self.surface_bs = None

        # linear weights between the two drivers a point sits between,
        # which is what the reference rig paints
        self.skin = None
        self.u_pos = u_pos

    # -----------------------------------------------------
    def _bind_surface(self):
        """Skin the ribbon to the driver joints."""

        self.skin = pm.skinCluster(
            self.driver_jnt, self.surface, tsb=True, nw=1, mi=2,
            n=self.getName("ribbon_skinCluster"))

        step = 1.0 / (self.n_driver - 1)
        for i, u in enumerate(self.u_pos):
            t = min(max(u, 0.0), 1.0) / step
            near = min(int(t), self.n_driver - 2)
            w = t - near

            weights = [(self.driver_jnt[near], 1.0 - w),
                       (self.driver_jnt[near + 1], w)]
            pm.skinPercent(
                self.skin, "%s.cv[%s][0:3]" % (self.surface.name(), i),
                tv=weights)

    # -----------------------------------------------------
    def _add_bezier(self):
        """The bezier layer: curve, clusters, wire, blend shape, controls.

        The curve carries one anchor per driver control and two tangents in
        between. Its inner points are clustered; the clusters bend a copy of
        the ribbon through a wire deformer, and that copy is blended into the
        ribbon itself before the skin. So the bend is stored in the rest
        space of the ribbon and the skin carries it around.
        """

        n_points = _bezier_points(self.n_driver)
        cv_u = [float(k) / (n_points - 1) for k in range(n_points)]

        # ---------------------------------------------- the bent copy
        self.bezier_srf = pm.duplicate(
            self.surface, n=self.getName("ribbon_bezier_srf"))[0]
        _reparent(self.deform_grp, self.bezier_srf)
        transform.resetTransform(self.bezier_srf)

        # ---------------------------------------------- the curve
        # a piecewise bezier: every anchor is a triple knot, so the curve
        # runs through the anchors and the points in between are handles
        knots = []
        for k in range(self.n_driver):
            knots += [k / float(self.n_driver - 1)] * 3

        self.bezier_crv = _transform_of(pm.curve(
            d=3, p=[list(self.point(u)) for u in cv_u], k=knots,
            n=self.getName("ribbon_bezier_crv")))
        _reparent(self.deform_grp, self.bezier_crv)
        transform.resetTransform(self.bezier_crv)

        wire_node = pm.wire(
            self.bezier_srf, w=self.bezier_crv, dds=(0, self.length * 100.0),
            n=self.getName("ribbon_wire"))[0]
        wire_node.attr("rotation").set(1.0)

        base = pm.PyNode("%sBaseWire" % self.bezier_crv.name())
        _reparent(self.deform_grp, base)
        base.attr("visibility").set(False)

        # ---------------------------------------------- into the ribbon
        self.surface_bs = pm.blendShape(
            self.bezier_srf, self.surface, w=[(0, 1.0)], foc=True,
            n=self.getName("ribbon_bezier_bs"))[0]

        # ---------------------------------------------- clusters
        cluster_grp = primitive.addTransform(
            self.deform_grp, self.getName("bezier_cluster_grp"))

        self.cluster_grp = {}
        # the two ends of the curve stay where the drivers put them, only
        # the inner points are animated
        for k in range(1, n_points - 1):
            handle = pm.cluster(
                "%s.cv[%s]" % (self.bezier_crv.name(), k),
                n=self.getName("bezier%s_cluster" % k))[1]

            m = transform.setMatrixPosition(self.frame, self.point(cv_u[k]))
            npo = primitive.addTransform(
                cluster_grp, self.getName("bezier%s_cluster_npo" % k), m)
            grp = primitive.addTransform(
                npo, self.getName("bezier%s_cluster_grp" % k), m)
            _reparent(grp, handle)
            handle.attr("visibility").set(False)

            self.cluster_grp[k] = grp

        # the tangents of an anchor hang off it, so moving the anchor takes
        # its handles along
        for i in range(1, self.n_driver - 1):
            for k in (3 * i - 1, 3 * i + 1):
                if k in self.cluster_grp:
                    npo = self.cluster_grp[k].getParent()
                    _reparent(self.cluster_grp[3 * i], npo)

        # ---------------------------------------------- controls
        self.bezier_ctl_grp = primitive.addTransform(
            self.root, self.getName("bezier_ctl_grp"))

        offset = self.width * self.settings["bezierCtlOffset"]
        self.bezier_ctl = {}
        self.bezier_drv = []

        for i in range(self.n_driver):
            m = transform.setMatrixPosition(
                self.frame, self.point(float(i) / (self.n_driver - 1)))

            npo = primitive.addTransform(
                self.bezier_ctl_grp, self.getName("bezier%s_drv_npo" % i), m)
            drv = primitive.addTransform(
                npo, self.getName("bezier%s_drv" % i), m)
            applyop.gear_matrix_cns(self.driver_jnt[i], npo)
            self.bezier_drv.append(drv)

            anchor = drv
            if 0 < i < self.n_driver - 1:
                anchor = self._add_bezier_ctl(
                    drv, "bezier%s" % i, cv_u[3 * i], offset, 3 * i,
                    self.color_ik, "diamond")

            for k, tag in ((3 * i - 1, "tanIn"), (3 * i + 1, "tanOut")):
                if k not in self.cluster_grp:
                    continue
                self._add_bezier_ctl(
                    anchor, "bezier%s_%s" % (i, tag), cv_u[k], offset, k,
                    self.color_fk, "sphere")

    # -----------------------------------------------------
    def _add_bezier_ctl(self, parent, name, u, offset, cv, color, shape):
        """One bezier control, wired to the cluster of its curve point.

        The control lives on a group that rides the ribbon, so it follows the
        deformed shape; what drives the cluster is its LOCAL transform, which
        is the offset the animator dialled in, read in the rest space of the
        curve.
        """

        m = transform.setMatrixPosition(self.frame, self.point(u, -offset))

        npo = primitive.addTransform(parent, self.getName(name + "_npo"), m)

        ctl = self.addCtl(
            npo, name + "_ctl", m, color, shape,
            w=self.width * 0.5 * self.settings["ctlSize"],
            h=self.width * 0.5 * self.settings["ctlSize"],
            d=self.width * 0.5 * self.settings["ctlSize"],
            tp=self.driver_ctl[0])

        attribute.setKeyableAttributes(ctl)
        attribute.setInvertMirror(ctl, MIRROR_CHANNELS)

        grp = self.cluster_grp[cv]
        for att in ("translate", "rotate", "scale"):
            pm.connectAttr(ctl.attr(att), grp.attr(att))

        # a line back to what the control hangs off, so the handles read
        icon.connection_display_curve(
            self.getName(name + "_crv"), [ctl, parent])

        self.bezier_ctl[cv] = ctl
        return ctl

    # -----------------------------------------------------
    def _add_driven(self):
        """The joints that ride the surface."""

        # the skin has to be the last deformer of the surface, so bind it
        # once the blend shape is in place
        self._bind_surface()

        self.driven_grp = primitive.addTransform(
            self.deform_grp, self.getName("driven_grp"))

        self.driven_npo = []
        self.driven_volume = []
        self.driven_ref = []
        self.driven_u = []

        shape = self.surface.getShape()

        for i in range(self.n_driven):
            u = (i + 0.5) / float(self.n_driven)
            self.driven_u.append(u)

            m = transform.setMatrixPosition(self.frame, self.point(u))

            npo = primitive.addTransform(
                self.driven_grp, self.getName("div%s_npo" % i), m)
            vol = primitive.addTransform(
                npo, self.getName("div%s_volume" % i), m)
            ref = primitive.addTransform(
                vol, self.getName("div%s_ref" % i), m)

            posi = pm.createNode(
                "pointOnSurfaceInfo",
                n=self.getName("div%s_pointOnSurfaceInfo" % i))
            pm.connectAttr(shape.attr("local"), posi.attr("inputSurface"))
            posi.attr("parameterU").set(u)
            posi.attr("parameterV").set(0.5)
            posi.attr("turnOnPercentage").set(True)

            # +Y along the ribbon, +X across it, +Z against the surface
            # normal, which is the frame the driver controls are built on.
            # Both cross products are taken, so unlike the reference rig the
            # frame comes out right handed instead of scaled -1 in Z.
            cross_x = pm.createNode(
                "vectorProduct", n=self.getName("div%s_axisX" % i))
            cross_x.attr("operation").set(2)
            cross_x.attr("normalizeOutput").set(True)
            pm.connectAttr(posi.attr("normalizedNormal"),
                           cross_x.attr("input1"))
            pm.connectAttr(posi.attr("normalizedTangentU"),
                           cross_x.attr("input2"))

            cross_z = pm.createNode(
                "vectorProduct", n=self.getName("div%s_axisZ" % i))
            cross_z.attr("operation").set(2)
            cross_z.attr("normalizeOutput").set(True)
            pm.connectAttr(cross_x.attr("output"), cross_z.attr("input1"))
            pm.connectAttr(posi.attr("normalizedTangentU"),
                           cross_z.attr("input2"))

            ffm = pm.createNode(
                "fourByFourMatrix", n=self.getName("div%s_matrix" % i))
            for row, src in ((0, cross_x), (2, cross_z)):
                for col, ax in enumerate("XYZ"):
                    pm.connectAttr(src.attr("output" + ax),
                                   ffm.attr("in%s%s" % (row, col)))
            for col, ax in enumerate("XYZ"):
                pm.connectAttr(posi.attr("normalizedTangentU" + ax),
                               ffm.attr("in1%s" % col))
                pm.connectAttr(posi.attr("position" + ax),
                               ffm.attr("in3%s" % col))

            dm = pm.createNode(
                "decomposeMatrix", n=self.getName("div%s_decompose" % i))
            pm.connectAttr(ffm.attr("output"), dm.attr("inputMatrix"))
            pm.connectAttr(dm.attr("outputTranslate"), npo.attr("translate"))
            pm.connectAttr(dm.attr("outputRotate"), npo.attr("rotate"))

            self.driven_npo.append(npo)
            self.driven_volume.append(vol)
            self.driven_ref.append(ref)

        # ---------------------------------------------- deform joints
        self.jnt_pos.append(
            [self.driver_ctl[0], "root", "component_jnt_org", False])
        for i, ref in enumerate(self.driven_ref):
            self.jnt_pos.append(
                [ref, "div%s" % i, "component_jnt_org", False])
        self.jnt_pos.append(
            [self.driver_ctl[-1], "tip", "component_jnt_org", False])

    # =====================================================
    # ATTRIBUTES
    # =====================================================
    def addAttributes(self):
        """Create the anim and setup rig attributes for the component"""

        self.volume_att = self.addAnimParam(
            "manualVolume", "Manual Volume", "double",
            self.settings["manualVolume"], -1, 5)

        self.auto_volume_att = self.addAnimParam(
            "autoVolume", "Auto Volume", "double",
            self.settings["autoVolume"], 0, 1)

        self.gradual_att = self.addAnimParam(
            "gradualVolume", "Gradual Volume", "double",
            self.settings["gradualVolume"], 0, 1)

        self.intensity_att = self.addAnimParam(
            "gradualIntensity", "Gradual Intensity", "double",
            self.settings["gradualIntensity"], -10, 10)

        self.spread_att = self.addAnimParam(
            "gradualSpread", "Gradual Spread", "double",
            self.settings["gradualSpread"], -10, 10)

        if self.n_mid:
            self.mid_vis_att = self.addAnimParam(
                "midCtlVis", "Mid Controls", "bool", True)

        if self.use_bezier:
            self.bezier_vis_att = self.addAnimParam(
                "bezierCtlVis", "Bezier Controls", "bool", False)

    # =====================================================
    # OPERATORS
    # =====================================================
    def addOperators(self):
        """Create operators and set the relations for the component rig"""

        self._volume_operators()
        self._visibility_operators()

    # -----------------------------------------------------
    def _volume_operators(self):
        """Squash the driven joints when the ribbon is pulled."""

        # how long the ribbon is right now
        arc = pm.createNode(
            "arcLengthDimension", n=self.getName("arcLengthShape"))
        arc_tra = arc.getParent()
        pm.rename(arc_tra, self.getName("arcLength"))
        _reparent(self.deform_grp, arc_tra)
        transform.resetTransform(arc_tra)
        arc_tra.attr("visibility").set(False)
        pm.connectAttr(self.surface.getShape().attr("local"),
                       arc.attr("nurbsGeometry"))
        arc.attr("uParamValue").set(1.0)
        arc.attr("vParamValue").set(0.5)

        # ... against how long it was built, scaled with the module so a
        # scaled rig does not squash on its own
        module_scale = node.createDistNode(self.scale_loc[0],
                                           self.scale_loc[1])
        rest = node.createMulNode(self.length, module_scale.attr("distance"))
        # outputX and not output: a divide node fed the whole compound would
        # take 0 / 0 on the two channels nothing uses and warn about it
        stretch = node.createDivNode(arc.attr("arcLength"),
                                     rest.attr("outputX"))

        manual = node.createAddNode(1.0, self.volume_att)
        auto = node.createDivNode(manual.attr("output"),
                                  stretch.attr("outputX"))

        for n, name in ((module_scale, "moduleScale_distance"),
                        (rest, "restLength_mul"),
                        (stretch, "stretch_div"),
                        (manual, "manualVolume_add"),
                        (auto, "autoVolume_div")):
            pm.rename(n, self.getName(name))

        volume = pm.createNode("blendTwoAttr", n=self.getName("volume_blend"))
        pm.connectAttr(manual.attr("output"), volume.attr("input[0]"))
        pm.connectAttr(auto.attr("outputX"), volume.attr("input[1]"))
        pm.connectAttr(self.auto_volume_att, volume.attr("attributesBlender"))

        squared = node.createPowNode(volume.attr("output"), 2.0)

        intensity = _remap_range(
            self.intensity_att, self.getName("gradualIntensity_remap"))
        spread = _remap_range(
            self.spread_att, self.getName("gradualSpread_remap"))

        for i, vol_grp in enumerate(self.driven_volume):
            # 0 at both ends of the ribbon, 1 in the middle
            falloff = 1.0 - abs(2.0 * self.driven_u[i] - 1.0)

            remap = pm.createNode(
                "remapValue", n=self.getName("div%s_gradual_remap" % i))
            remap.attr("inputValue").set(falloff)
            remap.attr("inputMin").set(0.0)
            # the middle of the ribbon lands halfway along the curve, not at
            # its end: past the knot the curve is a straight run into
            # `volume ** 2` and nothing the animator dials would move it,
            # so the deepest joint would stop answering to intensity and
            # spread. The reference rig maps its joints the same way.
            remap.attr("inputMax").set(2.0)
            remap.attr("outputMin").set(1.0)
            pm.connectAttr(squared.attr("outputX"), remap.attr("outputMax"))

            for k, (pos, val) in enumerate(((0.0, 0.0), (1.0, 1.0))):
                remap.attr("value[%s].value_Position" % k).set(pos)
                remap.attr("value[%s].value_FloatValue" % k).set(val)
                remap.attr("value[%s].value_Interp" % k).set(3)
            remap.attr("value[2].value_Interp").set(3)
            pm.connectAttr(spread.attr("outValue"),
                           remap.attr("value[2].value_Position"))
            pm.connectAttr(intensity.attr("outValue"),
                           remap.attr("value[2].value_FloatValue"))

            blend = pm.createNode(
                "blendTwoAttr", n=self.getName("div%s_gradual_blend" % i))
            pm.connectAttr(volume.attr("output"), blend.attr("input[0]"))
            pm.connectAttr(remap.attr("outValue"), blend.attr("input[1]"))
            pm.connectAttr(self.gradual_att, blend.attr("attributesBlender"))

            # the two axes across the ribbon, +Y runs along it
            pm.connectAttr(blend.attr("output"), vol_grp.attr("scaleX"))
            pm.connectAttr(blend.attr("output"), vol_grp.attr("scaleZ"))

    # -----------------------------------------------------
    def _visibility_operators(self):
        """Show and hide the control layers."""

        if self.n_mid:
            for npo in self.driver_npo[1:-1]:
                pm.connectAttr(self.mid_vis_att, npo.attr("visibility"))

        if self.use_bezier:
            pm.connectAttr(self.bezier_vis_att,
                           self.bezier_ctl_grp.attr("visibility"))

    # =====================================================
    # CONNECTOR
    # =====================================================
    def setRelation(self):
        """Set the relation beetween object from guide to rig"""

        self.relatives["root"] = self.driver_ctl[0]
        self.relatives["tip"] = self.driver_ctl[-1]

        self.controlRelatives["root"] = self.driver_ctl[0]
        self.controlRelatives["tip"] = self.driver_ctl[-1]

        # the joint list is root, the driven joints, then the tip
        self.jointRelatives["root"] = 0
        self.jointRelatives["tip"] = self.n_driven + 1

        self.aliasRelatives["root"] = "root"
        self.aliasRelatives["tip"] = "tip"

    def connect_standard(self):
        """standard connection definition for the component"""
        self.parent.addChild(self.root)


##########################################################
# HELPERS
##########################################################


def _transform_of(node):
    """The transform of whatever a creation command handed back."""
    if isinstance(node, (list, tuple)):
        node = node[0]
    if isinstance(node, pm.nodetypes.Transform):
        return node
    return node.getParent()


def _reparent(parent, node):
    """Parent a node, whether or not it is already there."""
    if node.getParent() != parent:
        parent.addChild(node)


def _matrix_pos(m):
    """Position of a matrix."""
    return datatypes.Vector(m[3][0], m[3][1], m[3][2])


def _matrix_axis(m, i):
    """Normalized axis `i` of a matrix."""
    v = datatypes.Vector(m[i][0], m[i][1], m[i][2])
    if v.length() < 1e-9:
        return datatypes.Vector(0, 0, 0)
    return v.normal()


def _remap_range(att, name):
    """Map a -10 .. 10 channel into the 0 .. 1 a remap knot lives in.

    The ends are pulled in by a thousandth so a knot never lands exactly on
    another one, which is what makes a remap curve flip.
    """

    remap = pm.createNode("remapValue", n=name)
    pm.connectAttr(att, remap.attr("inputValue"))
    remap.attr("inputMin").set(-10.0)
    remap.attr("inputMax").set(10.0)
    remap.attr("outputMin").set(0.001)
    remap.attr("outputMax").set(0.999)

    return remap
