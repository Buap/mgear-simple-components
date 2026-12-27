"""Component Simple Lips 01 module.

Rebuild of the "simple lips" setup as a Shifter component.

Rig logic
---------
Four main controls drive the mouth shape: the upper lip center, the lower lip
center and the two corners. Each of them carries a tweak control that drives
its own joint, plus a target for each neighbouring in between point::

    move_npo / move_ctl                    floats in front of the lips, its
                                           tx / ty drive region_npo by SDK
    region_npo                             whole mouth, rotate pivot at the
    +- mouth_ctl                           arc center behind the lips
      +- upper_follow                      follows the mouth module upper lip
      |   +- upper_npo / upper_ctl
      |       +- upper_tweak_ctl           -> upper joint
      |       +- upperL_tgtA, upperR_tgtA
      +- lower_follow                      follows the mouth module lower lip
      |   +- lower_npo / lower_ctl
      |       +- lower_tweak_ctl           -> lower joint
      |       +- lowerL_tgtA, lowerR_tgtA
      +- cornerLag_npo                     keeps the corners behind the arc
        +- cornerL_follow                  blend of the two, by cornerFollow
        |   +- cornerL_npo / cornerL_ctl
        |       +- cornerL_tweak_ctl       -> cornerL joint
        |       +- upperL_tgtB, lowerL_tgtB
        +- cornerR_follow ...
      +- upperL_npo <- parentCns(upperL_tgtA, upperL_tgtB)
          +- upperL_ctl                    -> upperL joint

The four in between controls are parent constrained between one target under
the upper/lower control and one under the corner control, so they blend
between the two automatically. They also inherit the look/jaw follow for
free, because their targets live inside the followed groups.
"""

import math

import pymel.core as pm
from pymel.core import datatypes
from pymel import versions

from mgear.shifter import component

from mgear.core import attribute, transform, primitive, applyop, curve, icon


# main points, driven by their own control
MAIN = ("upper", "lower", "cornerL", "cornerR")

# in between points, blended between a main point and a corner
# name: (main point, corner)
MID = {
    "upperL": ("upper", "cornerL"),
    "upperR": ("upper", "cornerR"),
    "lowerL": ("lower", "cornerL"),
    "lowerR": ("lower", "cornerR"),
}

# joint order
POINTS = ("upper", "lower", "cornerL", "cornerR",
          "upperL", "upperR", "lowerL", "lowerR")

# The move control does not translate the lips sideways, it rotates every
# lip point around a common center behind the mouth, so the joints travel
# along an arc that follows the curve of the face. That center comes from
# the 'rotcenter' locator of the referenced mouth guide; MOVE_ARC_RADIUS is
# only the fallback, in mouth half widths, when there is no reference.
MOVE_ARC_RADIUS = 2.2

# The travel settings say how much the lips move for a given control move,
# so the arc angle is derived from the real distance to the rotation center
# rather than being a fixed number of degrees, which would mean something
# different for every rotation center. The 'moveMaxAngle' setting caps that
# angle: it is the furthest the lips are allowed to swing at full control
# deflection, whatever the travel asks for.

# The corners lag behind the rest of the mouth: in the reference rig their
# joint carriers are driven through a 0.5 multiplier, so they only sweep half
# the arc while the lip centers sweep all of it. That is what keeps the mouth
# from sliding as one rigid piece, the rim stretches into the move instead.
MOVE_CORNER_LAG = 0.5

# The lag eats into the rim: the leading half closes by angle * (1 - lag)
# while the trailing half opens by the same amount. Past a point the lip
# centers pile onto the leading corner and the rim stops reading as one
# curve. The leading half is not allowed to lose more than this fraction of
# its angular width, whatever lag was asked for.
MOVE_RIM_KEEP = 0.6

# ---------------------------------------------------------- control shapes
# Copied from the reference facial rig: a circle on the mouth center, an arch
# over each lip center, a wedge pointing out of each corner and a box on every
# rim point. Every number below is the reference one divided by its mouth half
# width, so the same proportions land on any mouth (see `shape_size`).

# open, degree 3. Sits above the upper lip control, mirrored for the lower one
CTL_ARCH = ((-0.3361, 0.1230), (-0.3087, 0.1387), (-0.2062, 0.1703),
            (0.0, 0.1899), (0.2062, 0.1703), (0.3087, 0.1387),
            (0.3361, 0.1230))

# closed, degree 3. Points out of the mouth, mirrored for the right corner
CTL_WEDGE = ((0.2730, 0.1382), (0.1347, 0.1955), (0.1353, 0.1382),
             (0.1353, 0.0), (0.1353, -0.1382), (0.1347, -0.1955),
             (0.2730, -0.1382), (0.3302, 0.0))

# mGear icon sizes, same source: the mouth circle and the rim point boxes
CTL_CIRCLE_W = 0.3090
CTL_BOX_W = 0.1731

# The move control is not part of the reference rig, it gets a simplified pair
# of lips: an outline with a cupid's bow and a mouth line under it. The corner
# points are tripled so the outline keeps a sharp corner there instead of
# rounding into an oval. Same footprint as the crossarrow it replaces.
CTL_LIPS_OUTLINE = ((0.70, 0.0), (0.70, 0.0), (0.70, 0.0),
                    (0.52, 0.22), (0.34, 0.34),
                    (0.0, 0.04),
                    (-0.34, 0.34), (-0.52, 0.22),
                    (-0.70, 0.0), (-0.70, 0.0), (-0.70, 0.0),
                    (-0.42, -0.34), (0.0, -0.52), (0.42, -0.34))

CTL_LIPS_SEAM = ((-0.70, 0.0), (-0.40, -0.09), (0.0, -0.05),
                 (0.40, -0.09), (0.70, 0.0))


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

        self.c_pos = self.guide.pos["root"]
        self.loc_pos = {name: self.guide.pos[name] for name in POINTS}

        # ---------------------------------------------- mouth frame
        # The module frame follows the guide root orientation: the root's Z
        # is the mouth "forward". This keeps the center controls (mouth,
        # upper, lower) facing forward no matter how the rim locators are
        # spread out, e.g. curved into an arc or edited on one side only.
        # It is not derived from the corner positions anymore, so an
        # asymmetric rim does not yaw the whole mouth.
        root_m = self.guide.tra["root"]
        root_x = datatypes.Vector(root_m[0][0], root_m[0][1], root_m[0][2])
        root_y = datatypes.Vector(root_m[1][0], root_m[1][1], root_m[1][2])
        m_rot = transform.getRotationFromAxis(root_x, root_y, "xy", False)
        self.center_m = transform.setMatrixPosition(m_rot, self.c_pos)

        self.mouth_npo = primitive.addTransform(
            self.root, self.getName("mouth_npo"), self.center_m)

        # move control drive range: the mouth half width
        self.move_range = self._mouth_half_width()

        # The control shapes are proportional to the mouth itself rather than
        # to the guide size, so a wide or a narrow mouth still reads like the
        # reference rig. The ctlSize setting scales them as usual.
        self.shape_size = self.move_range * self.settings["ctlSize"]

        root_z = datatypes.Vector(root_m[2][0], root_m[2][1], root_m[2][2])

        # Whole mouth carrier, driven by the move control. It stays on the
        # mouth center like any npo group, only its rotate pivot is pushed
        # back to the mouth arc center, so rotating it slides every lip point
        # along an arc around the face instead of translating it sideways.
        # The group itself must stay on the center: the controls under it
        # keep zeroed channels that way, and the follow groups rely on their
        # rest local matrix being identity (see _apply_delta).
        self.arc_center = self._resolve_arc_center(root_z)

        # Turn the wanted travel into an angle. A point at `arc_radius` from
        # the center moves `arc_radius * sin(angle)` sideways, so asking for
        # a travel of one control unit gives the angle below and the lips
        # track the control instead of running ahead of it or lagging.
        arc_radius = max((self.c_pos - self.arc_center).length(), 1e-4)
        wanted = self.settings["moveSideTravel"] * self.move_range
        ratio = min(max(wanted / arc_radius, -1.0), 1.0)
        needed = math.degrees(math.asin(ratio))

        max_angle = self.settings["moveMaxAngle"]
        self.arc_angle = min(needed, max_angle)

        # How much of the arc the corners keep. The requested lag is only a
        # wish: the wider the swing is compared to the rim, the more it
        # would crush the leading half, so it gets pulled back up until the
        # rim still reads as one curve.
        self.corner_lag = self._resolve_corner_lag(m_rot)

        reached = arc_radius * math.sin(math.radians(self.arc_angle))
        if reached < wanted * 0.999:
            pm.displayInfo(
                "%s: the move control side travel would need %.1f degrees, "
                "capped at %.1f by Move Max Angle. The lips reach %.3f "
                "instead of %.3f at full deflection."
                % (self.fullName, needed, max_angle, reached, wanted))

        self.region_npo = primitive.addTransform(
            self.mouth_npo, self.getName("region_npo"), self.center_m)
        pm.xform(self.region_npo, worldSpace=True, rotatePivot=self.arc_center)

        self.mouth_ctl = self.addCtl(
            self.region_npo,
            "mouth_ctl",
            self.center_m,
            self.color_ik,
            "circle",
            w=CTL_CIRCLE_W * self.shape_size,
            ro=datatypes.Vector([1.5708, 0, 0]),
            # addCtl defaults every icon to degree 1, which would draw the
            # mouth circle as an octagon
            degree=3,
            tp=self.parentCtlTag,
            guide_loc_ref="root")

        # ---------------------------------------------- move control
        # Rebuild of the "mouth" control from the reference facial rig:
        # sliding it sideways slides the whole mouth along the face arc,
        # sliding it up / down raises / drops the mouth. In the reference rig
        # the control lives in a control box; here it floats in front of the
        # lips instead.
        # It sits on the forward axis of the guide root, moveCtlDistance away
        # from the module center. That distance is given in mouth half widths
        # so it means the same thing on any mouth.
        move_pos = self.c_pos + root_z * (self.settings["moveCtlDistance"]
                                          * self.move_range)
        move_m = transform.setMatrixPosition(m_rot, move_pos)

        self.move_npo = primitive.addTransform(
            self.mouth_npo, self.getName("move_npo"), move_m)

        self.move_ctl = self.addCtl(
            self.move_npo,
            "move_ctl",
            move_m,
            self.color_ik,
            "crossarrow",
            w=1.4 * self.ctl_size,
            ro=datatypes.Vector([1.5708, 0, 0]),
            tp=self.mouth_ctl,
            guide_loc_ref="root")

        self._set_ctl_shape(
            self.move_ctl,
            self.color_ik,
            [(_shape_points(CTL_LIPS_OUTLINE, self.shape_size), True),
             (_shape_points(CTL_LIPS_SEAM, self.shape_size), False)])

        attribute.setKeyableAttributes(self.move_ctl, ["tx", "ty"])
        pm.transformLimits(
            self.move_ctl,
            tx=(-self.move_range, self.move_range), etx=(True, True),
            ty=(-self.move_range, self.move_range), ety=(True, True))

        # ---------------------------------------------- corner lag
        # Second arc group, same pivot as region_npo but under the mouth
        # control. It winds part of the arc rotation back out, so the corners
        # only travel MOVE_CORNER_LAG of the angle the lip centers get. The
        # in between controls are constrained between a center target and a
        # corner target, so they pick up something in between for free and
        # the rim slides along the arc with a falloff instead of rigidly.
        self.corner_lag_npo = primitive.addTransform(
            self.mouth_ctl, self.getName("cornerLag_npo"), self.center_m)
        pm.xform(
            self.corner_lag_npo, worldSpace=True, rotatePivot=self.arc_center)

        # ---------------------------------------------- build
        self.follow_npo = {}
        self.ctl_npo = {}
        self.ctl = {}
        self.tweak_npo = {}
        self.tweak_ctl = {}
        self.target = {}

        for name in MAIN:
            self._add_main(name)
        for name in MID:
            self._add_mid(name)

        # ---------------------------------------------- joints
        for name in POINTS:
            driver = self.tweak_ctl.get(name, self.ctl.get(name))
            self.jnt_pos.append([driver, name, "parent_relative_jnt"])

    # -----------------------------------------------------
    def _mouth_half_width(self):
        """Half the corner to corner distance, the scale unit of the module.

        Every control shape and every distance setting is given in these,
        so they mean the same thing on a wide and on a narrow mouth.
        """
        return max(
            (self.guide.pos["cornerL"] - self.guide.pos["cornerR"]).length()
            * 0.5,
            0.1 * self.size)

    def _resolve_corner_lag(self, m_rot):
        """Corner lag that still leaves the rim looking like one curve.

        Every rim point ends up at `rest angle + arc angle * follow`, with
        follow 1 at the lip centers and `lag` at the corners. The leading
        half of the rim therefore closes by `angle * (1 - lag)`. Let that
        eat the whole half width and the centers land on top of the leading
        corner, which is exactly what a big swing with a small mouth does.
        So the lag is raised until the leading half keeps at least
        MOVE_RIM_KEEP of its angular width.
        """
        wanted = self.settings["moveCornerLag"]

        # angular half width of the rim, seen from the arc center
        x_axis = datatypes.Vector(m_rot[0][0], m_rot[0][1], m_rot[0][2])
        z_axis = datatypes.Vector(m_rot[2][0], m_rot[2][1], m_rot[2][2])
        rim_half = 0.0
        for name in POINTS:
            v = self.loc_pos[name] - self.arc_center
            rim_half = max(
                rim_half,
                abs(math.degrees(math.atan2(v.dot(x_axis), v.dot(z_axis)))))

        lag = wanted
        if self.arc_angle > 1e-4 and rim_half > 1e-4:
            floor = 1.0 - (1.0 - MOVE_RIM_KEEP) * rim_half / self.arc_angle
            lag = max(lag, floor)
        lag = min(max(lag, 0.0), 1.0)

        if lag > wanted + 1e-4:
            pm.displayInfo(
                "%s: corner lag raised from %.2f to %.2f. At %.1f degrees of "
                "swing the asked lag would close the leading half of the rim "
                "(%.1f degrees wide) onto the corner."
                % (self.fullName, wanted, lag, self.arc_angle, rim_half))
        return lag

    def _resolve_arc_center(self, root_z):
        """Center the lips swing around, from the mouth guide if possible.

        The mouth component already carries the point the mouth turns
        around, its 'rotcenter' locator, so the lips take it from there
        instead of guessing a second one. Only the guide is read, not the
        built rig, because this runs while the objects are still being
        created. Without a usable reference it falls back to a center
        MOVE_ARC_RADIUS mouth half widths behind the lips.
        """
        fallback = self.c_pos - root_z * (MOVE_ARC_RADIUS * self.move_range)

        center = None
        ref_name = self.settings["mouthRef"]
        if ref_name:
            comp = self.rig.findComponent(ref_name)
            if comp is not None:
                pos = getattr(comp.guide, "pos", {}).get("rotcenter")
                if pos is None:
                    pm.displayWarning(
                        "%s: the mouth reference '%s' has no 'rotcenter' "
                        "locator. The lips swing around a computed center "
                        "instead." % (self.fullName, ref_name))
                else:
                    center = datatypes.Vector(pos)

        if center is None:
            center = fallback

        # The mouth rotcenter is the jaw pivot, which is much closer than the
        # curve the lips actually slide on: the lips ride the front of the
        # face, the jaw hinges near the ear. Using it directly gives a very
        # tight arc, so the swing needed for a decent travel turns the mouth
        # almost sideways and the rim wraps around the center. moveArcRadius
        # keeps the direction of that center but pushes it out to its own
        # distance, given in mouth half widths.
        radius = self.settings["moveArcRadius"]
        if radius > 0.0:
            direction = center - self.c_pos
            if direction.length() < 1e-6:
                direction = -root_z
            center = self.c_pos + direction.normal() * (radius
                                                        * self.move_range)

        return center

    def _set_ctl_shape(self, ctl, color, curves):
        """Swap the icon of a control for one or more custom curves.

        `curves` is a list of (points, close) pairs. The control is still
        created by `addCtl`, so it keeps every bit of metadata Shifter puts
        on it; only the curves are exchanged here. The shape bookkeeping
        `addCtl` did on the icon it created is redone: color, shape name,
        history flag and the x-ray connection. A shape saved in the guide
        always wins, it is left untouched.
        """
        if self._has_stored_shape(ctl):
            return

        name = ctl.name().split("|")[-1]
        pm.delete(ctl.getShapes())

        for i, (points, close) in enumerate(curves):
            tmp = curve.addCurve(None, "%s_shapeTmp%s" % (name, i),
                                 list(points), close, 3, None)
            for shape in tmp.getShapes():
                pm.parent(shape, ctl, relative=True, shape=True)
                pm.rename(shape, name + "Shape")
            pm.delete(tmp)

        icon.setcolor(ctl, color)
        for shape in ctl.getShapes():
            shape.isHistoricallyInteresting.set(False)
            if versions.current() >= 20220000:
                pm.connectAttr(self.rig.ctlXRay_att,
                               shape.attr("alwaysDrawOnTop"))

    def _has_stored_shape(self, ctl):
        """True when addCtl restored a control shape saved in the guide."""
        buffer_name = ctl.name().split("|")[-1] + "_controlBuffer"
        return buffer_name in self.rig.guide.controllers

    def _point_matrix(self, name):
        """Control matrix for a rim point.

        By default every rim control (corners and the in between points, and
        also the upper / lower centers) inherits the orientation of its own
        guide locator, so a curved mouth follows the guide. Only the clean
        rotation is taken, the locator scale is ignored. Turn
        useLocatorOrientation off to force every rim control to the mouth
        frame instead.
        """
        if self.settings["useLocatorOrientation"]:
            m = self.guide.tra[name]
            x = datatypes.Vector(m[0][0], m[0][1], m[0][2])
            y = datatypes.Vector(m[1][0], m[1][1], m[1][2])
            rot = transform.getRotationFromAxis(x, y, "xy", False)
            return transform.setMatrixPosition(rot, self.loc_pos[name])
        return transform.setMatrixPosition(self.center_m, self.loc_pos[name])

    def _add_main(self, name):
        """Main control, its tweak control and the neighbour targets."""

        m = self._point_matrix(name)

        # the follow group sits on the mouth center, its rest local matrix has
        # to be identity for the follow math in _follow_operators. Both
        # corners hang off the lag group, so they still share a parent and
        # _apply_delta can drive them from one decompose.
        parent = (self.corner_lag_npo if name.startswith("corner")
                  else self.mouth_ctl)
        self.follow_npo[name] = primitive.addTransform(
            parent, self.getName(name + "_follow"), self.center_m)

        self.ctl_npo[name] = primitive.addTransform(
            self.follow_npo[name], self.getName(name + "_npo"), m)

        # The reference rig shapes have no Shifter icon, so the control is
        # built with the closest one and its curve swapped just below.
        # NOTE: icon.diamond crashes in mGear 4.2.7 when a rotation offset is
        # passed (one of its points is a tuple instead of a Vector), so the
        # corners use an unrotated diamond.
        if name.startswith("corner"):
            shape_kwargs = {"w": 0.55 * self.ctl_size}
            shape = "diamond"
        else:
            shape = "square"
            shape_kwargs = {
                "w": 1.1 * self.ctl_size,
                "d": 0.4 * self.ctl_size,
                "ro": datatypes.Vector([1.5708, 0, 0]),
            }

        self.ctl[name] = self.addCtl(
            self.ctl_npo[name],
            name + "_ctl",
            m,
            self.color_ik,
            shape,
            tp=self.mouth_ctl,
            guide_loc_ref=name,
            mirrorConf=self._mirror_conf(name),
            **shape_kwargs)

        if name.startswith("corner"):
            # wedge pointing away from the mouth center
            points = _shape_points(CTL_WEDGE, self.shape_size,
                                   flip_x=name.endswith("R"))
            close = True
        else:
            # arch riding over the upper lip, under the lower one
            points = _shape_points(CTL_ARCH, self.shape_size,
                                   flip_y=name == "lower")
            close = False

        self._set_ctl_shape(self.ctl[name], self.color_ik, [(points, close)])

        # tweak control, drives only its own joint
        self.tweak_npo[name] = primitive.addTransform(
            self.ctl[name], self.getName(name + "_tweak_npo"), m)

        self.tweak_ctl[name] = self.addCtl(
            self.tweak_npo[name],
            name + "_tweak_ctl",
            m,
            self.color_fk,
            "cube",
            w=CTL_BOX_W * self.shape_size,
            h=CTL_BOX_W * self.shape_size,
            d=CTL_BOX_W * self.shape_size,
            tp=self.ctl[name],
            mirrorConf=self._mirror_conf(name))

        # targets for the in between points that this control influences
        for mid_name, (main, corner) in MID.items():
            if name not in (main, corner):
                continue
            tag = "A" if name == main else "B"
            self.target[(mid_name, tag)] = primitive.addTransform(
                self.ctl[name],
                self.getName(mid_name + "_tgt" + tag),
                self._point_matrix(mid_name))

    def _add_mid(self, name):
        """In between control, blended between its two neighbours."""

        m = self._point_matrix(name)

        self.ctl_npo[name] = primitive.addTransform(
            self.mouth_ctl, self.getName(name + "_npo"), m)

        self.ctl[name] = self.addCtl(
            self.ctl_npo[name],
            name + "_ctl",
            m,
            self.color_fk,
            "cube",
            w=CTL_BOX_W * self.shape_size,
            h=CTL_BOX_W * self.shape_size,
            d=CTL_BOX_W * self.shape_size,
            tp=self.mouth_ctl,
            guide_loc_ref=name,
            mirrorConf=self._mirror_conf(name))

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

        self.upperFollow_att = self.addAnimParam(
            "upperFollow",
            "Follow Upper Lip",
            "double",
            self.settings["upperFollow"],
            0.0,
            1.0)

        self.lowerFollow_att = self.addAnimParam(
            "lowerFollow",
            "Follow Lower Lip",
            "double",
            self.settings["lowerFollow"],
            0.0,
            1.0)

        self.cornerFollow_att = self.addAnimParam(
            "cornerFollow",
            "Corners Follow Jaw",
            "double",
            self.settings["cornerFollow"],
            0.0,
            1.0)

    # =====================================================
    # OPERATORS
    # =====================================================
    def addOperators(self):
        """Create operators and set the relations for the component rig"""

        self._move_operators()
        self._mid_operators()
        self._follow_operators()

    # -----------------------------------------------------
    def _move_operators(self):
        """Drive the whole mouth region from the move control.

        Same mechanism as the reference facial rig: the control's tx becomes
        a rotation of the region group around the arc center behind the
        lips, so the joints travel along an arc instead of a straight line;
        ty is a small up / down translation. Driven keys with linear
        tangents, the control's transform limits clamp the driver range.
        """
        rng = self.move_range

        angle = self.arc_angle
        up = self.settings["moveUpTravel"] * rng

        # the corners only keep `corner_lag` of the arc, the lag group takes
        # the rest back out
        lag_angle = angle * (self.corner_lag - 1.0)

        # driven node, driver, [values keyed at -rng / 0 / +rng]
        sdk = (
            (self.region_npo, self.move_ctl.attr("tx"), "rotateY",
             (-angle, 0.0, angle)),
            (self.region_npo, self.move_ctl.attr("ty"), "translateY",
             (-up, 0.0, up)),
            (self.corner_lag_npo, self.move_ctl.attr("tx"), "rotateY",
             (-lag_angle, 0.0, lag_angle)),
        )

        for node, driver, attr, values in sdk:
            driven = node.attr(attr)
            for dv, v in zip((-rng, 0.0, rng), values):
                pm.setDrivenKeyframe(
                    driven, cd=driver, dv=dv, v=v,
                    itt="linear", ott="linear")

    # -----------------------------------------------------
    def _mid_operators(self):
        """Blend each in between control between its two neighbours."""

        bias = self.settings["cornerBias"]

        for name, (main, corner) in MID.items():
            tgt_main = self.target[(name, "A")]
            tgt_corner = self.target[(name, "B")]

            cns = pm.parentConstraint(
                tgt_main, tgt_corner, self.ctl_npo[name], maintainOffset=False)
            cns.interpType.set(2)

            weights = pm.parentConstraint(cns, q=True, weightAliasList=True)
            targets = pm.parentConstraint(cns, q=True, targetList=True)
            for target, weight in zip(targets, weights):
                if target == tgt_main:
                    weight.set(1.0 - bias)
                else:
                    weight.set(bias)

    # -----------------------------------------------------
    def _follow_operators(self):
        """Make the lip sections ride the referenced mouth component."""

        lipup_ctl, liplow_ctl = self._get_mouth_reference()
        if lipup_ctl is None:
            return

        identity = pm.createNode(
            "composeMatrix", n=self.getName("identity_matrix"))

        up_delta = self._local_delta(lipup_ctl, "lipUp")
        low_delta = self._local_delta(liplow_ctl, "lipLow")

        up_weighted = applyop.gear_intmatrix_op(
            identity.attr("outputMatrix"), up_delta, self.upperFollow_att)
        low_weighted = applyop.gear_intmatrix_op(
            identity.attr("outputMatrix"), low_delta, self.lowerFollow_att)

        # the corners sit between the two: 0 stays with the upper lip and so
        # does not drop with the jaw, 1 rides the lower lip all the way down
        corner_blend = applyop.gear_intmatrix_op(
            up_weighted.attr("output"),
            low_weighted.attr("output"),
            self.cornerFollow_att)

        self._apply_delta(up_weighted.attr("output"), ["upper"], "upper")
        self._apply_delta(low_weighted.attr("output"), ["lower"], "lower")
        self._apply_delta(
            corner_blend.attr("output"), ["cornerL", "cornerR"], "corner")

    def _local_delta(self, driver, name):
        """Transform delta of `driver` since the build pose, in root space.

        Measured relative to this component's own root, not in world space:
        delta = R0 * D0^-1 * D * R^-1.

        Whatever the driver and this component have in common cancels out
        that way. It has to: when both hang off the same head, rotating the
        head changes the driver's world matrix even though nobody touched
        the lips, and a world space delta would push that motion into the
        follow groups, which already inherit it through the hierarchy. The
        lips would get the head twice.
        """
        root_rest = self.root.getMatrix(worldSpace=True)
        driver_rest = driver.getMatrix(worldSpace=True)

        mm = pm.createNode("multMatrix", n=self.getName(name + "_delta"))
        mm.attr("matrixIn[0]").set(root_rest * driver_rest.inverse())
        pm.connectAttr(driver.attr("worldMatrix[0]"), mm.attr("matrixIn[1]"))
        pm.connectAttr(self.root.attr("worldInverseMatrix[0]"),
                       mm.attr("matrixIn[2]"))
        return mm.attr("matrixSum")

    def _apply_delta(self, delta_plug, names, label):
        """Apply a root space delta to follow groups, keeping their parent.

        local = parentMatrix * R^-1 * delta * R * parentInverseMatrix, so the
        children get exactly `delta` in the component root space while the
        mouth control above still works normally.
        """
        first = self.follow_npo[names[0]]

        mm = pm.createNode("multMatrix", n=self.getName(label + "_followLocal"))
        pm.connectAttr(first.attr("parentMatrix[0]"), mm.attr("matrixIn[0]"))
        pm.connectAttr(self.root.attr("worldInverseMatrix[0]"),
                       mm.attr("matrixIn[1]"))
        pm.connectAttr(delta_plug, mm.attr("matrixIn[2]"))
        pm.connectAttr(self.root.attr("worldMatrix[0]"), mm.attr("matrixIn[3]"))
        pm.connectAttr(first.attr("parentInverseMatrix[0]"),
                       mm.attr("matrixIn[4]"))

        dm = pm.createNode(
            "decomposeMatrix", n=self.getName(label + "_followDecompose"))
        pm.connectAttr(mm.attr("matrixSum"), dm.attr("inputMatrix"))

        for name in names:
            npo = self.follow_npo[name]
            pm.connectAttr(dm.attr("outputTranslate"), npo.attr("translate"))
            pm.connectAttr(dm.attr("outputRotate"), npo.attr("rotate"))
            pm.connectAttr(dm.attr("outputScale"), npo.attr("scale"))

    def _get_mouth_reference(self):
        """Resolve mouthRef into the (upper lip, lower lip) controls."""

        ref_name = self.settings["mouthRef"]
        if not ref_name:
            return None, None

        comp = self.rig.findComponent(ref_name)
        if comp is None:
            pm.displayWarning(
                "%s: the mouth reference '%s' is not a component of this rig. "
                "The lips follow is skipped." % (self.fullName, ref_name))
            return None, None

        lipup_ctl = getattr(comp, "lipup_ctl", None)
        liplow_ctl = getattr(comp, "liplow_ctl", None)

        if lipup_ctl is None or liplow_ctl is None:
            pm.displayWarning(
                "%s: the component '%s' has no lipup_ctl / liplow_ctl. Point "
                "the mouth reference to a mouth_01 or mouth_02 guide. The "
                "lips follow is skipped." % (self.fullName, ref_name))
            return None, None

        return lipup_ctl, liplow_ctl

    # =====================================================
    # CONNECTOR
    # =====================================================
    def setRelation(self):
        """Set the relation beetween object from guide to rig"""
        self.relatives["root"] = self.mouth_ctl
        self.controlRelatives["root"] = self.mouth_ctl
        self.jointRelatives["root"] = 0
        self.aliasRelatives["root"] = "mouth"

        for i, name in enumerate(POINTS):
            ctl = self.tweak_ctl.get(name, self.ctl[name])
            self.relatives[name] = ctl
            self.controlRelatives[name] = ctl
            self.jointRelatives[name] = i
            self.aliasRelatives[name] = name

    def connect_standard(self):
        """standard connection definition for the component"""
        self.parent.addChild(self.root)


##########################################################
# HELPERS
##########################################################


def _shape_points(points, size, flip_x=False, flip_y=False):
    """Scale a normalized control shape into the control XY plane."""
    scale_x = -size if flip_x else size
    scale_y = -size if flip_y else size
    return [datatypes.Vector(x * scale_x, y * scale_y, 0.0)
            for x, y in points]
