"""Component Simple Eyelid 02 module.

Version 2 of `simple_eyelid_01`. Same eyelid rig, plus a master control on
the module root: a circle sitting on the eyeball center that moves and
scales the whole eye - the eyelids built by this module **and** the eyeball
built by the `eye_01` component referenced in the settings.

Rig logic
---------
The module root is the center of the eyeball. Every eyelid control drives a
rotation around that center, so the joint always slides on the surface of the
eyeball sphere.

Everything the module builds now hangs under the eye control::

    root
      +- eye_ctl_npo
          +- eye_ctl                       (circle, translate + scale)
              +- center                    (eyeball center, oriented frame)
              +- <lid>_ctl_npo ...

Per eyelid (upper / lower) the chain under `center` is::

    center
      +- <lid>_follow                      (look direction follow)
      |   +- <lid>_drive                   (control + blink rotation)
      |       +- <lid>_rest                (aimed at the guide locator)
      |           +- <lid>_ctlRef          (control target on the sphere)
      +- <lid>_jntRot                      (same rotation, but clamped by the
          |                                  maximum opening angle)
          +- <lid>_jntRest                 (aimed at the guide locator)
              +- <lid>_jntPos              (joint driver on the sphere)

Every driven rotation happens in the eyeball frame, above the aimed rest
group, never inside it. The rest frame is tilted up or down by the lid
elevation, so spinning the lid sideways in that frame would tip its up
axis out of the vertical and the lid would visibly roll around the axis
that points out of the eye. In the eyeball frame the sideways move is a
plain spin around the eye vertical axis, which is what sliding along the
eyeball means, and it adds no roll.

The corners (inner / outer) are plain controls placed on the sphere, only the
look direction follow is applied on top of them.

The referenced eye module is not reparented, its component root is driven by
the world delta of the eye control since the build pose. That happens in
`finalize`, the last build step, so the eye component is already parented and
its root transform is free to be connected. See `_eye_module_operators`.
"""

import math

import pymel.core as pm
from pymel.core import datatypes

from mgear.shifter import component

from mgear.core import attribute, transform, primitive


RAD2DEG = 180.0 / math.pi

LIDS = ("upper", "lower")
CORNERS = ("inner", "outer")

# maximum control driven rotation, in degrees. See _lid_operators.
CTL_ROT_GUARD = 120.0

# In the eyeball frame a positive rotateX swings the aim towards -Y, so
# moving a lid up is a negative rotateX, and a positive rotateY swings the
# aim towards +X. Both lids share this, the frame is the same for them.
UP_SIGN = -1.0
SIDE_SIGN = 1.0

# eye control diameter, in eye radii, before the eyeCtlSize setting
EYE_CTL_WIDTH = 2.4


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
        self.loc_pos = {
            name: self.guide.pos[name] for name in LIDS + CORNERS
        }

        # ---------------------------------------------- eyeball frame
        # +Z looks out of the eye, +Y is up
        centroid = datatypes.Vector(0, 0, 0)
        for p in self.loc_pos.values():
            centroid += p
        centroid = centroid / 4.0

        z_dir = centroid - self.c_pos
        if z_dir.length() < 1e-6:
            z_dir = datatypes.Vector(0, 0, 1)
        y_dir = self.loc_pos["upper"] - self.loc_pos["lower"]

        m_rot = transform.getRotationFromAxis(z_dir, y_dir, "zy", False)
        self.center_m = transform.setMatrixPosition(m_rot, self.c_pos)

        self.c_x = _axis(self.center_m, 0)
        self.c_y = _axis(self.center_m, 1)

        # ---------------------------------------------- eye control
        # Master control of the whole eye, on the module root. Everything
        # this component builds hangs under it, and the referenced eye
        # module is driven from it in `finalize`.
        self._add_eye_ctl()

        self.center_npo = primitive.addTransform(
            self.eye_ctl, self.getName("center"), self.center_m)

        # ---------------------------------------------- build
        self.rest_npo = {}
        self.follow_npo = {}
        self.drive_npo = {}
        self.ctlRef = {}
        self.jntRot = {}
        self.jntRest = {}
        self.jntPos = {}
        self.ctl_npo = {}
        self.ctl_inv = {}
        self.ctl = {}

        self.radius = {}
        self.open_limit = {}
        self.blink_angle = {}

        for name in LIDS:
            self._add_lid(name)
        for name in CORNERS:
            self._add_corner(name)

        self._compute_blink_angles()

        # ---------------------------------------------- joints
        self.jnt_pos.append([self.jntPos["upper"], "upper",
                             "parent_relative_jnt"])
        self.jnt_pos.append([self.jntPos["lower"], "lower",
                             "parent_relative_jnt"])
        self.jnt_pos.append([self.ctl["inner"], "inner",
                             "parent_relative_jnt"])
        self.jnt_pos.append([self.ctl["outer"], "outer",
                             "parent_relative_jnt"])

    # -----------------------------------------------------
    def _add_eye_ctl(self):
        """Circle control on the module root, moves and scales the eye.

        Its radius comes from the guide itself: the furthest locator is the
        eyeball radius, and the circle is drawn a bit outside of it, so the
        icon reads as a ring around the eye whatever the eye size is. The
        `eyeCtlSize` setting scales it from there.
        """
        self.eye_radius = max(
            (p - self.c_pos).length() for p in self.loc_pos.values())
        self.eye_radius = max(self.eye_radius, 1e-3 * self.size)

        width = EYE_CTL_WIDTH * self.eye_radius * self.settings["eyeCtlSize"]

        self.eye_ctl_npo = primitive.addTransform(
            self.root, self.getName("eye_ctl_npo"), self.center_m)

        self.eye_ctl = self.addCtl(
            self.eye_ctl_npo,
            "eye_ctl",
            self.center_m,
            self.color_ik,
            "circle",
            w=width,
            # the circle icon is drawn in the XZ plane, stand it up so it
            # faces the same way as the eye
            ro=datatypes.Vector([math.pi * 0.5, 0, 0]),
            # addCtl defaults every icon to degree 1, which would draw the
            # circle as an octagon
            degree=3,
            tp=self.parentCtlTag,
            guide_loc_ref="root",
            mirrorConf=[1, 0, 0, 0, 1, 1, 0, 0, 0])

        keyable = list(self.t_params)
        if self.settings["eyeCtlRotation"]:
            keyable += list(self.r_params)
        keyable += list(self.s_params)
        attribute.setKeyableAttributes(self.eye_ctl, keyable)

    def _rest_matrix(self, name):
        """Frame at the eye center, +Z aimed at the guide locator."""
        return transform.getTransformLookingAt(
            self.c_pos,
            self.loc_pos[name],
            datatypes.Vector(self.c_y.x, self.c_y.y, self.c_y.z),
            "zy",
            False)

    def _add_lid(self, name):
        """Build the rotation chain, the joint driver and the control."""

        m_rest = self._rest_matrix(name)
        radius = (self.loc_pos[name] - self.c_pos).length()
        self.radius[name] = radius

        # maximum opening angle: local rotateX of the guide locator. The
        # upper lid opens going up, which is a negative rotateX in the
        # eyeball frame, the lower one opens going down.
        open_angle = abs(_local_rot_x(self.guide.tra[name],
                                      self.guide.tra["root"]))
        direction = 1.0 if name == "upper" else -1.0
        self.open_limit[name] = direction * UP_SIGN * open_angle

        # ------------------------------------------------ hierarchy
        # the driven groups stay in the eyeball frame, the aimed rest frame
        # hangs under them
        self.follow_npo[name] = primitive.addTransform(
            self.center_npo, self.getName(name + "_follow"), self.center_m)

        self.drive_npo[name] = primitive.addTransform(
            self.follow_npo[name], self.getName(name + "_drive"),
            self.center_m)

        self.rest_npo[name] = primitive.addTransform(
            self.drive_npo[name], self.getName(name + "_rest"), m_rest)

        self.ctlRef[name] = primitive.addTransform(
            self.rest_npo[name], self.getName(name + "_ctlRef"), m_rest)
        self.ctlRef[name].attr("tz").set(radius)

        self.jntRot[name] = primitive.addTransform(
            self.center_npo, self.getName(name + "_jntRot"), self.center_m)

        self.jntRest[name] = primitive.addTransform(
            self.jntRot[name], self.getName(name + "_jntRest"), m_rest)

        self.jntPos[name] = primitive.addTransform(
            self.jntRest[name], self.getName(name + "_jntPos"), m_rest)
        self.jntPos[name].attr("tz").set(radius)

        # ------------------------------------------------ control
        t_ctl = transform.setMatrixPosition(m_rest, self.loc_pos[name])

        self.ctl_npo[name] = primitive.addTransform(
            self.eye_ctl, self.getName(name + "_ctl_npo"), t_ctl)
        self.ctl_inv[name] = primitive.addTransform(
            self.ctl_npo[name], self.getName(name + "_ctl_inv"), t_ctl)

        ctl_w = 1.1 / 3.0 * self.ctl_size
        ctl_h = 0.55 / 2.0 * self.ctl_size

        self.ctl[name] = self.addCtl(
            self.ctl_inv[name],
            name + "_ctl",
            t_ctl,
            self.color_ik,
            "square",
            w=ctl_w,
            d=ctl_h,
            ro=datatypes.Vector([math.pi * 0.5, 0, 0]),
            tp=self.eye_ctl,
            guide_loc_ref=name,
            mirrorConf=[1, 0, 0, 0, 0, 1, 0, 0, 0])

        # the lid triangle points away from the eye opening, so it reads as
        # the lid it drives: up on the upper lid, down on the lower one. A
        # shape stored in the guide always wins over the default one.
        if not self._has_stored_shape(self.ctl[name]):
            _triangle_shape(self.ctl[name], ctl_w, ctl_h, name == "upper")

        attribute.setKeyableAttributes(self.ctl[name], ["tx", "ty", "rz"])

    def _has_stored_shape(self, ctl):
        """True when addCtl restored a control shape saved in the guide."""
        buffer_name = ctl.name().split("|")[-1] + "_controlBuffer"
        return buffer_name in self.rig.guide.controllers

    def _add_corner(self, name):
        """Eye corner control, only driven by the look direction follow."""

        m_rest = self._rest_matrix(name)
        t_ctl = transform.setMatrixPosition(m_rest, self.loc_pos[name])

        self.follow_npo[name] = primitive.addTransform(
            self.center_npo, self.getName(name + "_follow"), self.center_m)

        self.ctl_npo[name] = primitive.addTransform(
            self.follow_npo[name], self.getName(name + "_ctl_npo"), t_ctl)

        self.ctl[name] = self.addCtl(
            self.ctl_npo[name],
            name + "_ctl",
            t_ctl,
            self.color_fk,
            "diamond",
            w=0.25 * self.ctl_size,
            tp=self.eye_ctl,
            guide_loc_ref=name,
            mirrorConf=[1, 0, 0, 0, 1, 1, 0, 0, 0])

        attribute.setKeyableAttributes(self.ctl[name], self.tr_params)

    def _compute_blink_angles(self):
        """Drive rotation, in the eyeball frame, that reaches the other lid.

        The drive group sits in the eyeball frame with the rest frame under
        it, so the rotation that takes lid L onto lid O is
        `Q_L^-1 * Q_O`, with Q the rest orientation inside the eyeball
        frame. Scaling it by the blink height gives the meeting point of
        the blink.
        """
        zero = datatypes.Vector(0, 0, 0)
        rot_c = transform.setMatrixPosition(self.center_m, zero)
        rot_u = transform.setMatrixPosition(self._rest_matrix("upper"), zero)
        rot_l = transform.setMatrixPosition(self._rest_matrix("lower"), zero)

        q_u = rot_u * rot_c.inverse()
        q_l = rot_l * rot_c.inverse()

        self.blink_angle["upper"] = _euler_deg(q_u.inverse() * q_l)
        self.blink_angle["lower"] = _euler_deg(q_l.inverse() * q_u)

    # =====================================================
    # ATTRIBUTES
    # =====================================================
    def addAttributes(self):
        """Create the anim and setup rig attributes for the component"""

        self.blink_att = self.addAnimParam(
            "blink", "Blink", "double", 0.0, 0.0, 1.0)

        self.blinkHeight_att = self.addAnimParam(
            "blinkHeight",
            "Blink Height",
            "double",
            self.settings["blinkHeight"],
            0.0,
            1.0)

        self.moveSpeed_att = self.addAnimParam(
            "moveSpeed",
            "Move Speed",
            "double",
            self.settings["moveSpeed"],
            0.001,
            50.0)

        # Lives on the lid control itself, not on the ui host: it is a tweak
        # of that one lid, handy to have under the cursor.
        self.lidOut_att = {}
        for name in LIDS:
            self.lidOut_att[name] = attribute.addAttribute(
                self.ctl[name],
                "lidOut",
                "double",
                0.0,
                niceName="Lid Out",
                keyable=True)

        self.follow_att = {}
        for name in LIDS + CORNERS:
            self.follow_att[name] = self.addAnimParam(
                name + "Follow",
                "Follow " + name.capitalize(),
                "double",
                self.settings["follow" + name.capitalize()],
                0.0,
                1.0)

    # =====================================================
    # OPERATORS
    # =====================================================
    def addOperators(self):
        """Create operators and set the relations for the component rig"""

        for name in LIDS:
            self._lid_operators(name)

        self._follow_operators()

    # -----------------------------------------------------
    def _lid_operators(self, name):

        ctl = self.ctl[name]
        radius = self.radius[name]

        # ------------------------------------------ control -> rotation
        # `moveSpeed` 1.0 keeps the control glued under the cursor: moving it
        # one unit slides it one unit along the eyeball surface.
        speed = RAD2DEG / max(radius, 1e-5)

        rot_x = self._mul(ctl.attr("ty"), speed * UP_SIGN,
                          name + "_ctlRotX")
        rot_x = self._mul(rot_x, self.moveSpeed_att, name + "_ctlRotXSpeed")

        rot_y = self._mul(ctl.attr("tx"), speed * SIDE_SIGN,
                          name + "_ctlRotY")
        rot_y = self._mul(rot_y, self.moveSpeed_att, name + "_ctlRotYSpeed")

        # Safety clamp. Way past any usable eyelid angle, it only keeps the
        # euler decomposition feeding the joint below the 180 degrees wrap.
        guard = pm.createNode("clamp", n=self.getName(name + "_ctlRotClamp"))
        pm.connectAttr(rot_x, guard.attr("inputR"))
        pm.connectAttr(rot_y, guard.attr("inputG"))
        guard.attr("min").set(-CTL_ROT_GUARD, -CTL_ROT_GUARD, 0)
        guard.attr("max").set(CTL_ROT_GUARD, CTL_ROT_GUARD, 0)
        rot_x = guard.attr("outputR")
        rot_y = guard.attr("outputG")

        # ------------------------------------------ blink target
        if name == "upper":
            height = self.blinkHeight_att
        else:
            rev = pm.createNode("reverse", n=self.getName(name + "_blinkRev"))
            pm.connectAttr(self.blinkHeight_att, rev.attr("inputX"))
            height = rev.attr("outputX")

        angle = self.blink_angle[name]
        blink_x = self._mul(height, angle[0], name + "_blinkX")
        blink_y = self._mul(height, angle[1], name + "_blinkY")

        # ------------------------------------------ blend control / blink
        blend = pm.createNode("blendColors", n=self.getName(name + "_blink"))
        pm.connectAttr(self.blink_att, blend.attr("blender"))
        pm.connectAttr(blink_x, blend.attr("color1R"))
        pm.connectAttr(blink_y, blend.attr("color1G"))
        blend.attr("color1B").set(0)
        pm.connectAttr(rot_x, blend.attr("color2R"))
        pm.connectAttr(rot_y, blend.attr("color2G"))
        blend.attr("color2B").set(0)

        drive = self.drive_npo[name]
        pm.connectAttr(blend.attr("outputR"), drive.attr("rotateX"))
        pm.connectAttr(blend.attr("outputG"), drive.attr("rotateY"))

        # ------------------------------------------ clamped joint rotation
        # measured in the eyeball frame, which is where the drive and the
        # follow rotations live
        dm = self._local_decompose(drive, self.center_npo,
                                   name + "_jntRot")

        clamp = pm.createNode("clamp", n=self.getName(name + "_openClamp"))
        pm.connectAttr(dm.attr("outputRotate"), clamp.attr("input"))

        limit = self.open_limit[name]
        if limit < 0:
            clamp.attr("min").set(limit, -180, -180)
            clamp.attr("max").set(180, 180, 180)
        else:
            clamp.attr("min").set(-180, -180, -180)
            clamp.attr("max").set(limit, 180, 180)

        pm.connectAttr(clamp.attr("output"), self.jntRot[name].attr("rotate"))

        # lid twist
        pm.connectAttr(ctl.attr("rz"), self.jntPos[name].attr("rotateZ"))

        # lid out: slides the joint along the eyeball normal, so the lid can
        # sit off the sphere, in front of or behind the eyeball surface
        out = pm.createNode("addDoubleLinear",
                            n=self.getName(name + "_lidOut"))
        pm.connectAttr(self.lidOut_att[name], out.attr("input1"))
        out.attr("input2").set(radius)
        pm.connectAttr(out.attr("output"),
                       self.jntPos[name].attr("translateZ"))

        # ------------------------------------------ control follows the ball
        self._matrix_cns(self.ctlRef[name], self.ctl_npo[name],
                         name + "_ctlTrack")

        neg = pm.createNode("multiplyDivide",
                            n=self.getName(name + "_ctlInverse"))
        pm.connectAttr(ctl.attr("translate"), neg.attr("input1"))
        neg.attr("input2").set(-1, -1, -1)
        pm.connectAttr(neg.attr("output"),
                       self.ctl_inv[name].attr("translate"))

    # -----------------------------------------------------
    def _follow_operators(self):
        """Drive the follow groups from the referenced eye_01 component."""

        look_ctl, eye_root = self._get_eye_reference()
        if look_ctl is None:
            return

        # local rotation of the eye, relative to its rest pose
        mm = pm.createNode("multMatrix", n=self.getName("eyeLook_mulmatrix"))
        pm.connectAttr(look_ctl.attr("worldMatrix[0]"), mm.attr("matrixIn[0]"))
        pm.connectAttr(eye_root.attr("worldInverseMatrix[0]"),
                       mm.attr("matrixIn[1]"))

        rest = (look_ctl.getMatrix(worldSpace=True)
                * eye_root.getMatrix(worldSpace=True).inverse())
        mm.attr("matrixIn[2]").set(rest.inverse())

        dm = pm.createNode("decomposeMatrix",
                           n=self.getName("eyeLook_decompose"))
        pm.connectAttr(mm.attr("matrixSum"), dm.attr("inputMatrix"))

        # the euler above is expressed in the eye component root axes, map it
        # onto the eyeball frame of this module
        e_m = eye_root.getMatrix(worldSpace=True)
        s_x = 1.0 if _axis(e_m, 0).dot(self.c_x) >= 0 else -1.0
        s_y = 1.0 if _axis(e_m, 1).dot(self.c_y) >= 0 else -1.0

        up_mult = self.settings["followUpMult"]
        side_mult = self.settings["followSideMult"]

        for name in LIDS + CORNERS:
            f_x = self._mul(self.follow_att[name], up_mult * s_x,
                            name + "_followX")
            f_y = self._mul(self.follow_att[name], side_mult * s_y,
                            name + "_followY")

            md = pm.createNode("multiplyDivide",
                               n=self.getName(name + "_follow"))
            pm.connectAttr(dm.attr("outputRotate"), md.attr("input1"))
            pm.connectAttr(f_x, md.attr("input2X"))
            pm.connectAttr(f_y, md.attr("input2Y"))
            md.attr("input2Z").set(0)

            pm.connectAttr(md.attr("outputX"),
                           self.follow_npo[name].attr("rotateX"))
            pm.connectAttr(md.attr("outputY"),
                           self.follow_npo[name].attr("rotateY"))

    # =====================================================
    # FINALIZE
    # =====================================================
    def finalize(self):
        """Component finalize, plus the drive of the referenced eye module.

        The eye module is connected here, in the last build step, and not in
        `addOperators`: the component roots are parented during the Connect
        step, and parenting keeps the world position, which means writing on
        the very channels this drive connects. Doing it after every component
        is placed keeps that out of the way, and the rest pose read below is
        the final one.
        """
        super(Component, self).finalize()
        self._eye_module_operators()

    def _eye_module_operators(self):
        """Make the eye control move and scale the referenced eye module.

        The eye component is not reparented, its component root is driven
        instead: everything the eye module builds - the eyeball controls,
        the joints and the look at target - hangs under that root, so the
        whole module rides the control.

        The root is driven by the world delta of the eye control since the
        build pose, `restEye * restCtl^-1 * ctl.worldMatrix`, brought back
        into the local space of the eye root. Any parent both modules share,
        the head for instance, cancels out: it comes in through the control
        and goes back out through the eye root parent inverse, so the eye
        root keeps a constant local transform when only the head moves.
        """
        if not self.settings["driveEyeModule"]:
            return

        comp = self._get_eye_component()
        if comp is None:
            return

        target = comp.root

        channels = ["tx", "ty", "tz", "rx", "ry", "rz", "sx", "sy", "sz"]
        busy = [c for c in channels
                if target.attr(c).isLocked()
                or pm.listConnections(target.attr(c), s=True, d=False)]
        if busy:
            pm.displayWarning(
                "%s: the root of the eye module '%s' is already locked or "
                "driven on %s. The eye module is not attached to the eye "
                "control." % (self.fullName, target.name(), ", ".join(busy)))
            return

        rest = (target.getMatrix(worldSpace=True)
                * self.eye_ctl.getMatrix(worldSpace=True).inverse())

        mm = pm.createNode("multMatrix", n=self.getName("eyeDrive_mulmatrix"))
        mm.attr("matrixIn[0]").set(rest)
        pm.connectAttr(self.eye_ctl.attr("worldMatrix[0]"),
                       mm.attr("matrixIn[1]"))
        pm.connectAttr(target.attr("parentInverseMatrix[0]"),
                       mm.attr("matrixIn[2]"))

        dm = pm.createNode("decomposeMatrix",
                           n=self.getName("eyeDrive_decompose"))
        pm.connectAttr(mm.attr("matrixSum"), dm.attr("inputMatrix"))

        pm.connectAttr(dm.attr("outputTranslate"), target.attr("translate"))
        pm.connectAttr(dm.attr("outputRotate"), target.attr("rotate"))
        pm.connectAttr(dm.attr("outputScale"), target.attr("scale"))
        pm.connectAttr(dm.attr("outputShear"), target.attr("shear"))

    # -----------------------------------------------------
    def _get_eye_component(self):
        """Resolve the eyeRef setting into the eye component, or None."""

        ref_name = self.settings["eyeRef"]
        if not ref_name:
            return None

        comp = self.rig.findComponent(ref_name)
        if comp is None:
            pm.displayWarning(
                "%s: the eye reference '%s' is not a component of this rig. "
                "The look direction follow and the eye module drive are "
                "skipped." % (self.fullName, ref_name))
        return comp

    def _get_eye_reference(self):
        """Resolve the eyeRef setting into (eye control, eye component root)"""

        comp = self._get_eye_component()
        if comp is None:
            return None, None

        ref_name = self.settings["eyeRef"]

        look_ctl = getattr(comp, "eyeFK_ctl", None)
        if look_ctl is None:
            look_ctl = self.rig.findControlRelative(ref_name)

        if look_ctl is None or look_ctl == self.rig.global_ctl:
            pm.displayWarning(
                "%s: could not resolve a control from the eye reference '%s'. "
                "The look direction follow is skipped."
                % (self.fullName, ref_name))
            return None, None

        return look_ctl, comp.root

    # -----------------------------------------------------
    # node helpers
    # -----------------------------------------------------
    def _mul(self, input_a, input_b, name):
        """multDoubleLinear, `input_b` can be a value or an attribute."""
        n = pm.createNode("multDoubleLinear", n=self.getName(name))
        pm.connectAttr(input_a, n.attr("input1"))
        if isinstance(input_b, (int, float)):
            n.attr("input2").set(input_b)
        else:
            pm.connectAttr(input_b, n.attr("input2"))
        return n.attr("output")

    def _local_decompose(self, obj, ref, name):
        """Decompose the transform of `obj` relative to its ancestor `ref`."""
        mm = pm.createNode("multMatrix", n=self.getName(name + "_mulmatrix"))
        pm.connectAttr(obj.attr("worldMatrix[0]"), mm.attr("matrixIn[0]"))
        pm.connectAttr(ref.attr("worldInverseMatrix[0]"), mm.attr("matrixIn[1]"))

        dm = pm.createNode("decomposeMatrix",
                           n=self.getName(name + "_decompose"))
        pm.connectAttr(mm.attr("matrixSum"), dm.attr("inputMatrix"))
        return dm

    def _matrix_cns(self, driver, driven, name, srt="tr"):
        """Position/orient `driven` from the world matrix of `driver`."""
        mm = pm.createNode("multMatrix",
                           n=self.getName(name + "_cns_mulmatrix"))
        pm.connectAttr(driver.attr("worldMatrix[0]"), mm.attr("matrixIn[0]"))
        pm.connectAttr(driven.attr("parentInverseMatrix[0]"),
                       mm.attr("matrixIn[1]"))

        dm = pm.createNode("decomposeMatrix",
                           n=self.getName(name + "_cns_decompose"))
        pm.connectAttr(mm.attr("matrixSum"), dm.attr("inputMatrix"))

        if "t" in srt:
            pm.connectAttr(dm.attr("outputTranslate"), driven.attr("translate"))
        if "r" in srt:
            pm.connectAttr(dm.attr("outputRotate"), driven.attr("rotate"))
        if "s" in srt:
            pm.connectAttr(dm.attr("outputScale"), driven.attr("scale"))
        return dm

    # =====================================================
    # CONNECTOR
    # =====================================================
    def setRelation(self):
        """Set the relation beetween object from guide to rig"""
        self.relatives["root"] = self.eye_ctl
        self.relatives["upper"] = self.ctl["upper"]
        self.relatives["lower"] = self.ctl["lower"]
        self.relatives["inner"] = self.ctl["inner"]
        self.relatives["outer"] = self.ctl["outer"]

        self.controlRelatives["root"] = self.eye_ctl
        self.controlRelatives["upper"] = self.ctl["upper"]
        self.controlRelatives["lower"] = self.ctl["lower"]
        self.controlRelatives["inner"] = self.ctl["inner"]
        self.controlRelatives["outer"] = self.ctl["outer"]

        self.jointRelatives["root"] = 0
        self.jointRelatives["upper"] = 0
        self.jointRelatives["lower"] = 1
        self.jointRelatives["inner"] = 2
        self.jointRelatives["outer"] = 3

        self.aliasRelatives["root"] = "eyelid"
        self.aliasRelatives["upper"] = "upperLid"
        self.aliasRelatives["lower"] = "lowerLid"
        self.aliasRelatives["inner"] = "innerCorner"
        self.aliasRelatives["outer"] = "outerCorner"

    def connect_standard(self):
        """standard connection definition for the component"""
        self.parent.addChild(self.root)


##########################################################
# HELPERS
##########################################################


def _axis(m, index):
    """Return one of the 3 axis of a matrix as a normalized vector."""
    v = datatypes.Vector(m[index][0], m[index][1], m[index][2])
    v.normalize()
    return v


def _euler_deg(m):
    """XYZ euler of a matrix, in degrees."""
    rot = datatypes.TransformationMatrix(m).getRotation()
    return [math.degrees(rot.x), math.degrees(rot.y), math.degrees(rot.z)]


def _local_rot_x(m, parent_m):
    """Local rotateX of a guide locator relative to the guide root, in deg."""
    return _euler_deg(m * parent_m.inverse())[0]


def _triangle_shape(ctl, width, height, apex_up):
    """Reshape a control curve into a flat triangle in its local XY plane.

    Shifter has no triangle icon, so the control is created with the square
    icon and its curve is replaced in place. Replacing keeps the shape node
    itself, and with it the color, the naming and the x-ray connection that
    `addCtl` already set up.
    """
    half_w = width * 0.5
    apex_y = height * 0.5 if apex_up else height * -0.5
    base_y = -apex_y

    points = [(-half_w, base_y, 0.0),
              (half_w, base_y, 0.0),
              (0.0, apex_y, 0.0)]
    points.append(points[0])

    for shape in ctl.getShapes():
        pm.curve(shape.name(), replace=True, degree=1, periodic=True,
                 point=points, knot=list(range(len(points))))
