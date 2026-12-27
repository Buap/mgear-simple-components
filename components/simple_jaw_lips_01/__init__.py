"""Component Simple Jaw Lips 01 module.

simple_lips_01 and mGear's mouth_01 merged into a single component, so the
mouth needs one guide instead of two and there is only one set of lip
controls.

What changed against the two module setup
-----------------------------------------
* mouth_01's `lipup` / `liplow` locators are gone. They only ever placed a
  lip control and a teeth control on top of each other; here they come back
  as `teethup` / `teethlow`, driving the teeth alone. The lip rim of
  simple_lips_01 is the only lip control set left.
* `jawpivot` is the jaw hinge, what the jaw opening turns around, and `jaw`
  hangs off it to say where the control goes. `rotcenter` is the point the
  mouth twists around and the center the move control swings the rim around,
  the same two pivots mouth_01 has.
* The lip rim does not follow another component anymore: the upper section
  rides the upper jaw group, the lower section the lower one, both internal.
  No `mouthRef` setting, nothing to wire up.

The rig logic of the lip rim itself is unchanged, this component inherits it
from simple_lips_01. The jaw and teeth part is mouth_01, with its channels
and its driver network kept as they are.
"""

import pymel.core as pm
from pymel.core import datatypes

from mgear.core import attribute, primitive, transform

import simple_lips_01


# Control sizes, in mouth half widths, like every other shape in the lip rim.
JAW_CTL_W = 1.1
TEETH_CTL_W = 1.2


##########################################################
# COMPONENT
##########################################################


class Component(simple_lips_01.Component):
    """Shifter component Class"""

    # =====================================================
    # OBJECTS
    # =====================================================
    def addObjects(self):
        """Add all the objects needed to create the component."""

        # The jaw goes first so its joints come before the lip rim ones and
        # the lower teeth joint can name "jaw" as its parent.
        self._add_jaw()

        super(Component, self).addObjects()

    def _add_jaw(self):
        """The mouth_01 jaw rig: jaw control, jaw groups and teeth."""

        size = self._mouth_half_width()

        # ---------------------------------------------- jaw control
        jaw_m = transform.getTransformFromPos(self.guide.pos["jaw"])

        self.jaw_npo = primitive.addTransform(
            self.root, self.getName("jawCtl_npo"), jaw_m)

        self.jaw_ctl = self.addCtl(
            self.jaw_npo,
            "jaw_ctl",
            jaw_m,
            self.color_fk,
            "circle",
            w=JAW_CTL_W * size,
            ro=datatypes.Vector([1.5708, 0, 0]),
            # addCtl defaults every icon to degree 1
            degree=3,
            tp=self.parentCtlTag,
            guide_loc_ref="jaw")

        attribute.setKeyableAttributes(self.jaw_ctl, ["tx", "ty", "tz", "rz"])

        # ---------------------------------------------- jaw groups
        # Two pivots: the jaw twist turns around the rotcenter locator, the
        # jaw opening around the jawpivot locator, the hinge.
        #
        # Only the lower chain hangs under the twist group. The jaw is the
        # bone that turns; the upper lip, the upper teeth and the skull they
        # belong to do not, so the upper chain sits beside it and keeps its
        # rest orientation. The corners land in between anyway, they blend
        # the two by the cornerFollow channel.
        rot_m = transform.getTransformFromPos(self.guide.pos["rotcenter"])
        hinge_m = transform.getTransformFromPos(self.guide.pos["jawpivot"])

        self.mouth_center_npo = primitive.addTransform(
            self.root, self.getName("mouthCenter_npo"), rot_m)
        self.mouth_center = primitive.addTransform(
            self.mouth_center_npo, self.getName("mouthCenter"), rot_m)

        self.jawUp_npo = primitive.addTransform(
            self.mouth_center_npo, self.getName("jawUpper_npo"), hinge_m)
        self.jawUp_pos = primitive.addTransform(
            self.jawUp_npo, self.getName("jawUpper_pos"), hinge_m)
        self.jawUp_rot = primitive.addTransform(
            self.jawUp_pos, self.getName("jawUpper_rot"), hinge_m)

        self.jawLow_npo = primitive.addTransform(
            self.mouth_center, self.getName("jawLower_npo"), hinge_m)
        self.jawLow_pos = primitive.addTransform(
            self.jawLow_npo, self.getName("jawLower_pos"), hinge_m)
        self.jawLow_rot = primitive.addTransform(
            self.jawLow_pos, self.getName("jawLower_rot"), hinge_m)

        # ---------------------------------------------- teeth
        # Flat rings around the dental arch: the circle icon is built in the
        # ZX plane, so it is left unrotated, and degree 3 keeps it a smooth
        # circle instead of the octagon addCtl would default to.
        t = transform.getTransformFromPos(self.guide.pos["teethup"])

        self.teethup_npo = primitive.addTransform(
            self.jawUp_rot, self.getName("teethup_npo"), t)

        self.teethup_ctl = self.addCtl(
            self.teethup_npo,
            "teethup_ctl",
            t,
            self.color_ik,
            "circle",
            w=TEETH_CTL_W * size,
            degree=3,
            tp=self.jaw_ctl,
            guide_loc_ref="teethup")

        t = transform.getTransformFromPos(self.guide.pos["teethlow"])

        self.teethlow_npo = primitive.addTransform(
            self.jawLow_rot, self.getName("teethlow_npo"), t)

        self.teethlow_ctl = self.addCtl(
            self.teethlow_npo,
            "teethlow_ctl",
            t,
            self.color_ik,
            "circle",
            w=TEETH_CTL_W * size,
            degree=3,
            tp=self.jaw_ctl,
            guide_loc_ref="teethlow")

        # ---------------------------------------------- lip rim drivers
        # What the lip sections follow. In the two module setup these were
        # the lip controls of the mouth component; the rim replaces those, so
        # plain transforms carry the jaw motion instead. Where they sit does
        # not change the result, the follow only reads their delta, but the
        # lip points are the honest place for them.
        self.upper_driver = primitive.addTransform(
            self.jawUp_rot, self.getName("upperDriver"),
            transform.getTransformFromPos(self.guide.pos["upper"]))

        self.lower_driver = primitive.addTransform(
            self.jawLow_rot, self.getName("lowerDriver"),
            transform.getTransformFromPos(self.guide.pos["lower"]))

        # ---------------------------------------------- joints
        self.jnt_pos.append(
            [self.jawLow_rot, "jaw", "parent_relative_jnt", False])
        self.jnt_pos.append(
            [self.teethup_ctl, "teethup", "parent_relative_jnt", False])
        # relative 0 is the jaw joint
        self.jnt_pos.append([self.teethlow_ctl, "teethlow", "jaw", False])

    # -----------------------------------------------------
    def _resolve_arc_center(self, root_z):
        """The lips swing around the rotcenter locator of this guide.

        moveArcRadius still applies: it keeps the direction of that locator
        but pushes the center out to its own distance, in mouth half widths.
        Leave it at 0 to sit exactly on the locator.
        """
        center = datatypes.Vector(self.guide.pos["rotcenter"])

        if (center - self.c_pos).length() < 1e-6:
            pm.displayWarning(
                "%s: the rotcenter locator sits on the mouth center. The "
                "lips swing around a computed center instead."
                % self.fullName)
            center = self.c_pos - root_z * (
                simple_lips_01.MOVE_ARC_RADIUS * self.move_range)

        radius = self.settings["moveArcRadius"]
        if radius > 0.0:
            direction = center - self.c_pos
            if direction.length() < 1e-6:
                direction = -root_z
            center = self.c_pos + direction.normal() * (radius
                                                        * self.move_range)

        return center

    def _get_mouth_reference(self):
        """The lip rim follows this component's own jaw groups."""
        return self.upper_driver, self.lower_driver

    # =====================================================
    # ATTRIBUTES
    # =====================================================
    def addAttributes(self):
        """Create the anim and setup rig attributes for the component"""

        super(Component, self).addAttributes()

        # mouth_01 jaw channels, same defaults
        self.sideRotation_att = self.addAnimParam(
            "siderot", "Sides Rotation", "double", 20, 0, 100)
        self.vertRotation_att = self.addAnimParam(
            "vertrot", "Vertical Rotation", "double", 40, 0, 100)
        self.frontalTranslation_att = self.addAnimParam(
            "fronttrans", "Frontal Translation", "double", 1, 0, 1)
        self.verticalTranslation_att = self.addAnimParam(
            "verttrans", "Vertical Translation", "double", 0.2, 0, 1)
        self.followLips_att = self.addAnimParam(
            "followLips", "Follow Lips", "double", 0.05, 0, 1)
        self.lipsAlignSpeed_att = self.addAnimParam(
            "lipsAlignSpeed", "Lips Align Speed", "double", 10, 0, 100)

    # =====================================================
    # OPERATORS
    # =====================================================
    def addOperators(self):
        """Create operators and set the relations for the component rig"""

        super(Component, self).addOperators()

        self._jaw_operators()

    # -----------------------------------------------------
    def _jaw_operators(self):
        """The mouth_01 jaw network, node for node.

        The jaw control translation is turned into the rotation and the
        translation of the two jaw groups: ty opens the jaw, tx swings it
        sideways, tz pushes it forward. The upper group only picks up a
        fraction of that, `followLips`, so the upper lip trails the lower one
        a little instead of staying frozen.
        """

        def node(node_type, name):
            return pm.createNode(node_type, n=self.getName(name))

        # the jaw twist turns the lower jaw around the rotcenter. The upper
        # chain is not under this group, see _add_jaw
        pm.connectAttr(self.jaw_ctl.attr("rotateZ"),
                       self.mouth_center.attr("rotateZ"))

        md_vert_rot = node("multiplyDivide", "jawVertRot_md")
        md_side_rot = node("multiplyDivide", "jawSideRot_md")
        md_align = node("multiplyDivide", "jawLipsAlign_md")
        md_vert_trans = node("multiplyDivide", "jawVertTrans_md")
        md_front_trans = node("multiplyDivide", "jawFrontTrans_md")
        md_negate = node("multiplyDivide", "jawVertRotNeg_md")
        md_front_align = node("multiplyDivide", "jawFrontAlign_md")
        md_side_align = node("multiplyDivide", "jawSideAlign_md")

        clamp_align = node("clamp", "jawLipsAlign_clamp")

        cond_open = node("condition", "jawUpperOpen_cond")
        cond_side = node("condition", "jawUpperSide_cond")
        cond_trans = node("condition", "jawUpperTrans_cond")

        blend_rot = node("blendColors", "jawUpperRot_blend")
        blend_trans = node("blendColors", "jawUpperTrans_blend")

        # jaw control -> raw amounts
        pm.connectAttr(self.jaw_ctl.attr("translateY"),
                       md_vert_rot.attr("input1X"))
        pm.connectAttr(self.vertRotation_att, md_vert_rot.attr("input2X"))

        pm.connectAttr(self.jaw_ctl.attr("translateX"),
                       md_side_rot.attr("input1X"))
        pm.connectAttr(self.sideRotation_att, md_side_rot.attr("input2X"))

        pm.connectAttr(self.jaw_ctl.attr("translateY"),
                       md_align.attr("input1X"))
        pm.connectAttr(self.lipsAlignSpeed_att, md_align.attr("input2X"))

        pm.connectAttr(self.jaw_ctl.attr("translateY"),
                       md_vert_trans.attr("input1X"))
        pm.connectAttr(self.verticalTranslation_att,
                       md_vert_trans.attr("input2X"))

        pm.connectAttr(self.jaw_ctl.attr("translateZ"),
                       md_front_trans.attr("input1X"))
        pm.connectAttr(self.frontalTranslation_att,
                       md_front_trans.attr("input2X"))

        pm.connectAttr(md_vert_rot.attr("outputX"), md_negate.attr("input1X"))
        md_negate.attr("input2X").set(-1.0)

        pm.connectAttr(md_front_trans.attr("outputX"),
                       md_front_align.attr("input1X"))
        pm.connectAttr(clamp_align.attr("outputR"),
                       md_front_align.attr("input2X"))

        pm.connectAttr(cond_side.attr("outColorR"),
                       md_side_align.attr("input1X"))
        pm.connectAttr(clamp_align.attr("outputR"),
                       md_side_align.attr("input2X"))

        pm.connectAttr(md_align.attr("outputX"), clamp_align.attr("inputR"))
        clamp_align.attr("maxR").set(1.0)

        # the upper side only reacts while the jaw opens
        pm.connectAttr(md_negate.attr("outputX"),
                       cond_open.attr("colorIfTrueR"))
        pm.connectAttr(md_negate.attr("outputX"), cond_open.attr("firstTerm"))
        cond_open.attr("operation").set(4)
        cond_open.attr("colorIfFalseR").set(0)

        pm.connectAttr(md_side_rot.attr("outputX"),
                       cond_side.attr("colorIfFalseR"))
        pm.connectAttr(md_negate.attr("outputX"), cond_side.attr("firstTerm"))
        cond_side.attr("operation").set(2)

        pm.connectAttr(md_vert_trans.attr("outputX"),
                       cond_trans.attr("colorIfTrueR"))
        pm.connectAttr(md_vert_trans.attr("outputX"),
                       cond_trans.attr("firstTerm"))
        cond_trans.attr("operation").set(4)
        cond_trans.attr("colorIfFalseR").set(0)

        pm.connectAttr(self.followLips_att, blend_rot.attr("blender"))
        pm.connectAttr(md_negate.attr("outputX"), blend_rot.attr("color1R"))
        pm.connectAttr(md_side_rot.attr("outputX"), blend_rot.attr("color1G"))
        pm.connectAttr(cond_open.attr("outColorR"), blend_rot.attr("color2R"))
        pm.connectAttr(md_side_align.attr("outputX"),
                       blend_rot.attr("color2G"))

        pm.connectAttr(self.followLips_att, blend_trans.attr("blender"))
        pm.connectAttr(cond_trans.attr("outColorR"),
                       blend_trans.attr("color1R"))
        pm.connectAttr(md_front_trans.attr("outputX"),
                       blend_trans.attr("color1G"))
        pm.connectAttr(md_front_align.attr("outputX"),
                       blend_trans.attr("color2G"))

        # -> the jaw groups
        pm.connectAttr(md_negate.attr("outputX"),
                       self.jawLow_rot.attr("rotateX"))
        pm.connectAttr(md_side_rot.attr("outputX"),
                       self.jawLow_rot.attr("rotateY"))

        pm.connectAttr(blend_rot.attr("outputR"),
                       self.jawUp_rot.attr("rotateX"))
        pm.connectAttr(blend_rot.attr("outputG"),
                       self.jawUp_rot.attr("rotateY"))

        pm.connectAttr(cond_trans.attr("outColorR"),
                       self.jawLow_pos.attr("translateY"))
        pm.connectAttr(md_front_trans.attr("outputX"),
                       self.jawLow_pos.attr("translateZ"))

        pm.connectAttr(blend_trans.attr("outputR"),
                       self.jawUp_pos.attr("translateY"))
        pm.connectAttr(blend_trans.attr("outputG"),
                       self.jawUp_pos.attr("translateZ"))

    # =====================================================
    # CONNECTOR
    # =====================================================
    def setRelation(self):
        """Set the relation beetween object from guide to rig"""

        # joints: 0 jaw, 1 teethup, 2 teethlow, then the lip rim
        self.relatives["root"] = self.mouth_ctl
        self.controlRelatives["root"] = self.mouth_ctl
        self.jointRelatives["root"] = 0
        self.aliasRelatives["root"] = "mouth"

        for name in ("jaw", "jawpivot", "rotcenter"):
            self.relatives[name] = self.jawLow_rot
            self.controlRelatives[name] = self.jaw_ctl
            self.jointRelatives[name] = 0
            self.aliasRelatives[name] = "jaw"

        for i, name in enumerate(("teethup", "teethlow")):
            ctl = getattr(self, name + "_ctl")
            self.relatives[name] = ctl
            self.controlRelatives[name] = ctl
            self.jointRelatives[name] = i + 1
            self.aliasRelatives[name] = name

        for i, name in enumerate(simple_lips_01.POINTS):
            ctl = self.tweak_ctl.get(name, self.ctl[name])
            self.relatives[name] = ctl
            self.controlRelatives[name] = ctl
            self.jointRelatives[name] = i + 3
            self.aliasRelatives[name] = name
