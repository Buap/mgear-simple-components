"""Component Simple Head 01 module.

Rebuild of the "head" setup as a Shifter component.

Rig logic
---------
One head control with a space switch, and a small settings control next to
it holding the two follow channels::

    root
      +- spaces_npo
      |    +- root_space              the parent space, the neck
      |    +- body_space              parent constrained to the body reference
      +- head_npo                     orientCns(body_space, world_space,
           |                                    root_space)
           +- head_ctl                -> head joint
                +- end_npo            -> end joint, tip of the head
                +- settings_npo / settings_ctl

    world_space lives under the rig global control, so it does not inherit
    the neck.

The head always rides the neck in position: head_npo is a plain child of
the component root and nothing constrains its translation. Only the
orientation is switched, weighted as in the source rig::

    root  = (1 - world) * (1 - bodyOrient)
    body  = bodyOrient * (1 - world)
    world = world

so `world` wins over `bodyOrient`: at world = 1 the head keeps its
orientation in world space while still being carried around by the neck,
and `bodyOrient` swings the orientation from the neck over to the body.

In the source rig the placement is done by the poser nodes: mainPoser and
root_poser place the head, its `size` sets the tip of the head, and
control_poser places the settings control. Here that job belongs to the
guide: the guide root is the head, and the `end` and `settings` locators
carry the other two.

The jaw and the lips of the source rig are deliberately left out, that part
is covered by mGear's own mouth component.
"""

import pymel.core as pm
from pymel.core import datatypes

from mgear.shifter import component

from mgear.core import attribute, transform, primitive, vector


# joint order
POINTS = ("head", "end")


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

        self.head_pos = self.guide.pos["root"]
        self.end_pos = self.guide.pos["end"]
        self.settings_pos = self.guide.pos["settings"]

        self.length = vector.getDistance(self.head_pos, self.end_pos)
        self.ctl_size = max(self.length, 1e-4) * self.settings["ctlSize"]

        # ---------------------------------------------- head frame
        root_m = self.guide.tra["root"]
        root_y = datatypes.Vector(root_m[1][0], root_m[1][1], root_m[1][2])
        root_z = datatypes.Vector(root_m[2][0], root_m[2][1], root_m[2][2])

        if self.settings["aimToEnd"] and self.length > 1e-4:
            # the head aims at its own tip, the guide root's Z stays the
            # forward reference, so rolling the guide root rolls the head
            aim = (self.end_pos - self.head_pos).normal()
            m_rot = transform.getRotationFromAxis(aim, root_z, "yz", False)
        else:
            m_rot = transform.getRotationFromAxis(root_y, root_z, "yz", False)

        self.head_m = transform.setMatrixPosition(m_rot, self.head_pos)
        self.end_m = transform.setMatrixPosition(m_rot, self.end_pos)

        # ---------------------------------------------- spaces
        # root_space sits under the component root, so it is the parent
        # space: whatever the head is attached to, usually the neck.
        self.spaces_npo = primitive.addTransform(
            self.root, self.getName("spaces_npo"), self.head_m)

        self.root_space = primitive.addTransform(
            self.spaces_npo, self.getName("rootSpace"), self.head_m)

        # world space must not inherit the neck, it hangs off the global
        # control so it still travels with the character
        self.world_space = primitive.addTransform(
            self.rig.global_ctl, self.getName("worldSpace"), self.head_m)

        # body space is filled in addOperators, it needs the other
        # components to be built first
        self.body_space = None

        # ---------------------------------------------- head control
        self.head_npo = primitive.addTransform(
            self.root, self.getName("head_npo"), self.head_m)

        self.head_ctl = self.addCtl(
            self.head_npo,
            "head_ctl",
            self.head_m,
            self.color_ik,
            "cube",
            w=1.1 * self.ctl_size,
            h=1.0 * self.ctl_size,
            d=1.1 * self.ctl_size,
            po=datatypes.Vector([0, 0.5 * self.ctl_size, 0]),
            tp=self.parentCtlTag,
            guide_loc_ref="root")

        attribute.setKeyableAttributes(self.head_ctl)

        # tip of the head, it only carries the end joint
        self.end_npo = primitive.addTransform(
            self.head_ctl, self.getName("end_npo"), self.end_m)

        # ---------------------------------------------- settings control
        # Pure attribute holder, like the source rig: it rides the head and
        # has no transform channels of its own.
        settings_m = transform.setMatrixPosition(m_rot, self.settings_pos)

        self.settings_npo = primitive.addTransform(
            self.head_ctl, self.getName("settings_npo"), settings_m)

        self.settings_ctl = self.addCtl(
            self.settings_npo,
            "settings_ctl",
            settings_m,
            self.color_fk,
            "square",
            w=0.25 * self.ctl_size,
            d=0.25 * self.ctl_size,
            ro=datatypes.Vector([1.5708, 0, 0]),
            tp=self.head_ctl,
            guide_loc_ref="settings")

        attribute.setKeyableAttributes(self.settings_ctl, [])

        # ---------------------------------------------- joints
        self.jnt_pos.append([self.head_ctl, "head", "parent_relative_jnt"])
        self.jnt_pos.append([self.end_npo, "end", 0])

    # =====================================================
    # ATTRIBUTES
    # =====================================================
    def addAttributes(self):
        """Create the anim and setup rig attributes for the component"""

        # the follow channels live on the settings control, like the source
        # rig, not on the ui host
        self.world_att = attribute.addAttribute(
            self.settings_ctl,
            "world",
            "double",
            self.settings["worldDefault"],
            minValue=0.0,
            maxValue=1.0,
            keyable=True)

        self.bodyOrient_att = None
        if self.settings["bodyRef"]:
            self.bodyOrient_att = attribute.addAttribute(
                self.settings_ctl,
                "bodyOrient",
                "double",
                self.settings["bodyOrientDefault"],
                minValue=0.0,
                maxValue=1.0,
                keyable=True)

    # =====================================================
    # OPERATORS
    # =====================================================
    def addOperators(self):
        """Create operators and set the relations for the component rig"""

        self._add_body_space()
        self._space_operators()

    # -----------------------------------------------------
    def _add_body_space(self):
        """Make the body space follow the referenced component."""

        ref_name = self.settings["bodyRef"]
        if not ref_name:
            return

        comp = self.rig.findComponent(ref_name)
        if comp is None:
            pm.displayWarning(
                "%s: the body reference '%s' is not a component of this rig. "
                "The bodyOrient channel is skipped."
                % (self.fullName, ref_name))
            return

        driver = comp.controlRelatives.get("root")
        if driver is None:
            pm.displayWarning(
                "%s: the component '%s' has no root control to follow. The "
                "bodyOrient channel is skipped." % (self.fullName, ref_name))
            return

        self.body_space = primitive.addTransform(
            self.spaces_npo, self.getName("bodySpace"), self.head_m)

        pm.parentConstraint(driver, self.body_space, maintainOffset=True)

    # -----------------------------------------------------
    def _space_operators(self):
        """Blend the head orientation between the neck, world and body.

        The position always stays with the neck. Only the orientation is
        switched, and world overrides bodyOrient, as in the source rig.
        """
        # 1 - world
        rev_world = pm.createNode("reverse", n=self.getName("world_rev"))
        pm.connectAttr(self.world_att, rev_world.attr("inputX"))

        # The position is never switched: head_npo is a child of the
        # component root, so it always rides the parent, the neck. Only the
        # orientation is constrained.

        # ------------------------------------------------ orientation
        if self.body_space is not None:
            order = [self.body_space, self.world_space, self.root_space]
        else:
            order = [self.world_space, self.root_space]

        cns = pm.orientConstraint(
            *(order + [self.head_npo]), maintainOffset=False)
        cns.interpType.set(2)

        if self.body_space is not None:
            # 1 - bodyOrient
            rev_body = pm.createNode("reverse", n=self.getName("body_rev"))
            pm.connectAttr(self.bodyOrient_att, rev_body.attr("inputX"))

            # bodyOrient * (1 - world)
            body_w = pm.createNode(
                "multDoubleLinear", n=self.getName("bodyWeight"))
            pm.connectAttr(self.bodyOrient_att, body_w.attr("input1"))
            pm.connectAttr(rev_world.attr("outputX"), body_w.attr("input2"))

            # (1 - world) * (1 - bodyOrient)
            root_w = pm.createNode(
                "multDoubleLinear", n=self.getName("rootWeight"))
            pm.connectAttr(rev_world.attr("outputX"), root_w.attr("input1"))
            pm.connectAttr(rev_body.attr("outputX"), root_w.attr("input2"))
            root_plug = root_w.attr("output")
        else:
            root_plug = rev_world.attr("outputX")

        weights = pm.orientConstraint(cns, q=True, weightAliasList=True)
        targets = pm.orientConstraint(cns, q=True, targetList=True)
        for target, weight in zip(targets, weights):
            if target == self.world_space:
                pm.connectAttr(self.world_att, weight)
            elif target == self.body_space:
                pm.connectAttr(body_w.attr("output"), weight)
            else:
                pm.connectAttr(root_plug, weight)

    # =====================================================
    # CONNECTOR
    # =====================================================
    def setRelation(self):
        """Set the relation beetween object from guide to rig"""
        self.relatives["root"] = self.head_ctl
        self.relatives["end"] = self.end_npo
        # The settings locator stands for the settings control, not for the
        # head. mGear resolves a ui_host setting through findRelative, so
        # pointing this at the head control would quietly send every hosted
        # channel to the head control instead.
        self.relatives["settings"] = self.settings_ctl

        self.controlRelatives["root"] = self.head_ctl
        self.controlRelatives["end"] = self.head_ctl
        self.controlRelatives["settings"] = self.settings_ctl

        self.jointRelatives["root"] = 0
        self.jointRelatives["end"] = 1
        self.jointRelatives["settings"] = 0

        self.aliasRelatives["root"] = "head"
        self.aliasRelatives["end"] = "end"

    def connect_standard(self):
        """standard connection definition for the component"""
        self.parent.addChild(self.root)
