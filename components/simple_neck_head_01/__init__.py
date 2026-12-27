"""Component Simple Neck Head 01 module.

Rebuild of the Advanced Skeleton neck and head as a Shifter component.

Rig logic
---------
One neck control at the base of the neck turns the whole neck: its rotation
is shared out over the neck joints, the way the Advanced Skeleton
"inbetween" neck does it. Every neck joint past the first has a small FK
control of its own on top, hidden until `inbetweenVis` is on. The head sits
at the end of the chain and its orientation can be held in world space::

    root
      +- neck_npo / neck_ctl              bias, inbetweenVis
      +- neck0_npo
           +- neck0_inb                   <- w0 of neck_ctl (t, r, s)  -> jnt 0
                +- neck1_npo
                     +- neck1_inb         <- w1 of neck_ctl rotation
                          +- neck1_ctl                                 -> jnt 1
                               +- ...
                                    +- head_npo
                                         +- head_global   <- Global
                                              +- head_ctl              -> head
                                                   +- end_npo          -> end

    worldSpace lives under the rig global control, the Main of the
    Advanced Skeleton rig.

The share of every neck joint is a blendMatrix from the rest pose (identity)
to the local matrix of the neck control, the rotate weight read off a
remapValue on `bias`. With N joints, bias -10, 0 and 10 give:

    joint 0       0        1/N     1
    joint i > 0   1/(N-1)  1/N     0

linear in between, which for N = 3 is exactly the curves of the source rig.
The weights always add up to one, so the head ends up turned by the whole
rotation of the neck control. Only the first joint takes the translation
and the scale of the neck control, the rest of the chain inherits them.

All neck frames are the same at rest (the joints are spread evenly on a
straight line), which is what lets one local rotation be shared out between
them.

`asCompatible` (on by default) copies a quirk of the source rig: there the
decomposeMatrix of every neck joint past the first hands its rotation over
as xyz angles to a node that rotates in zyx. A turn on one axis comes out
the same, a turn on several axes does not, and the shares then no longer add
up to the whole turn of the neck control (a few degrees on a 20/-15/30
turn). On, the rig matches the source rig to the last digit and animation
from it plays the same. Off, the shares are exact and the head always ends
up turned by the whole neck control.

Head `Global` (0 - 10) blends the orientation of the head from riding the
neck to the orientation it has at rest under the global control. The
position always stays with the neck.

The eyes and the jaw of the source rig are left out: mGear has its own eye
and mouth components, and simple_eyelid / simple_jaw_lips of this repo.
"""

import pymel.core as pm
from pymel.core import datatypes

from mgear.shifter import component

from mgear.core import attribute, transform, primitive, vector


# rotate order of the controls, zyx as in the source rig
ROT_ORDER = 5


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

        self.division = max(1, self.settings["division"])

        root_pos = self.guide.pos["root"]
        head_pos = self.guide.pos["head"]
        end_pos = self.guide.pos["end"]

        self.neck_length = vector.getDistance(root_pos, head_pos)
        self.head_length = vector.getDistance(head_pos, end_pos)
        size = self.settings["ctlSize"]

        # ---------------------------------------------- frames
        # X runs down the chain, Y faces forward, the guide root's Z being
        # the forward reference: the axes of the source rig's joints.
        root_m = self.guide.tra["root"]
        forward = datatypes.Vector(root_m[2][0], root_m[2][1], root_m[2][2])

        neck_rot = transform.getRotationFromAxis(
            (head_pos - root_pos).normal(), forward, "xy", False)
        head_rot = transform.getRotationFromAxis(
            (end_pos - head_pos).normal(), forward, "xy", False)

        step = (head_pos - root_pos) / float(self.division)
        self.neck_m = [
            transform.setMatrixPosition(neck_rot, root_pos + step * i)
            for i in range(self.division)]
        self.head_m = transform.setMatrixPosition(head_rot, head_pos)
        self.end_m = transform.setMatrixPosition(head_rot, end_pos)

        neck_w = 0.65 * self.neck_length * size
        head_w = 1.25 * max(self.head_length, 1e-4) * size
        ring = datatypes.Vector([0, 0, 1.5708])  # circle around X

        # ---------------------------------------------- neck control
        self.neck_npo = primitive.addTransform(
            self.root, self.getName("neck_npo"), self.neck_m[0])

        self.neck_ctl = self.addCtl(
            self.neck_npo,
            "neck_ctl",
            self.neck_m[0],
            self.color_fk,
            "circle",
            w=neck_w,
            ro=ring,
            tp=self.parentCtlTag,
            guide_loc_ref="root")
        attribute.setKeyableAttributes(self.neck_ctl)
        self.neck_ctl.rotateOrder.set(ROT_ORDER)

        # ---------------------------------------------- neck chain
        self.neck_inb = []
        self.part_ctl = []
        self.part_twist = []
        parent = self.root
        tag = self.neck_ctl
        for i, m in enumerate(self.neck_m):
            npo = primitive.addTransform(
                parent, self.getName("neck%s_npo" % i), m)
            inb = primitive.addTransform(
                npo, self.getName("neck%s_inb" % i), m)
            if i > 0 and self.settings["asCompatible"]:
                # The source rig's quirk: the decomposeMatrix hands xyz
                # angles to a zyx node. See the module docstring.
                inb.rotateOrder.set(ROT_ORDER)
            self.neck_inb.append(inb)

            if i == 0:
                # the neck control drives the base itself, no extra control
                node = inb
            else:
                node = self.addCtl(
                    inb,
                    "neck%s_ctl" % i,
                    m,
                    self.color_fk,
                    "circle",
                    w=neck_w * 1.05,
                    ro=ring,
                    tp=tag)
                attribute.setKeyableAttributes(node)
                node.rotateOrder.set(ROT_ORDER)
                self.part_ctl.append(node)
                tag = node

            # the joint rides a leaf under the control that takes its share
            # of the head twist, the chain itself goes on from the control
            if i == 0:
                jnt_ref = node
            else:
                jnt_ref = primitive.addTransform(
                    node, self.getName("neck%s_twist" % i), m)
                self.part_twist.append(jnt_ref)

            self.jnt_pos.append([jnt_ref, i])
            parent = node

        self.neck_end = parent

        # ---------------------------------------------- head
        self.head_npo = primitive.addTransform(
            self.neck_end, self.getName("head_npo"), self.head_m)
        self.head_global = primitive.addTransform(
            self.head_npo, self.getName("head_global"), self.head_m)

        # world space must not inherit the neck, it hangs off the global
        # control so it still travels with the character
        self.world_space = primitive.addTransform(
            self.rig.global_ctl, self.getName("worldSpace"), self.head_m)

        self.head_ctl = self.addCtl(
            self.head_global,
            "head_ctl",
            self.head_m,
            self.color_ik,
            "circle",
            w=head_w,
            po=datatypes.Vector([self.head_length, 0, 0]),
            ro=ring,
            tp=tag,
            guide_loc_ref="head")
        attribute.setKeyableAttributes(self.head_ctl)
        self.head_ctl.rotateOrder.set(ROT_ORDER)

        # tip of the head, it only carries the end joint
        self.end_npo = primitive.addTransform(
            self.head_ctl, self.getName("end_npo"), self.end_m)

        self.jnt_pos.append([self.head_ctl, "head"])
        self.jnt_pos.append([self.end_npo, "end"])

    # =====================================================
    # ATTRIBUTES
    # =====================================================
    def addAttributes(self):
        """Create the anim and setup rig attributes for the component"""

        # on the controls themselves, where the source rig has them
        self.bias_att = attribute.addAttribute(
            self.neck_ctl,
            "bias",
            "double",
            self.settings["biasDefault"],
            minValue=-10.0,
            maxValue=10.0,
            keyable=True)

        self.inbetweenVis_att = attribute.addAttribute(
            self.neck_ctl,
            "inbetweenVis",
            "bool",
            False,
            keyable=False)
        pm.setAttr(self.inbetweenVis_att, channelBox=True)

        self.global_att = attribute.addAttribute(
            self.head_ctl,
            "Global",
            "double",
            self.settings["globalDefault"],
            minValue=0.0,
            maxValue=10.0,
            keyable=True)

    # =====================================================
    # OPERATORS
    # =====================================================
    def addOperators(self):
        """Create operators and set the relations for the component rig"""

        self._neck_share()
        self._head_global()
        self._head_twist()

        for ctl in self.part_ctl:
            for shape in ctl.getShapes():
                pm.connectAttr(self.inbetweenVis_att, shape.visibility)

    # -----------------------------------------------------
    def _bias_weight(self, i):
        """remapValue giving the share of joint i for the current bias."""
        n = self.division
        if n == 1:
            points = (1.0, 1.0, 1.0)
        elif i == 0:
            points = (0.0, 1.0 / n, 1.0)
        else:
            points = (1.0 / (n - 1), 1.0 / n, 0.0)

        rv = pm.createNode("remapValue", n=self.getName("neck%s_bias_rv" % i))
        rv.inputMin.set(-10.0)
        rv.inputMax.set(10.0)
        for k, (pos, value) in enumerate(zip((0.0, 0.5, 1.0), points)):
            rv.attr("value[%d].value_Position" % k).set(pos)
            rv.attr("value[%d].value_FloatValue" % k).set(value)
            rv.attr("value[%d].value_Interp" % k).set(1)  # linear
        pm.connectAttr(self.bias_att, rv.inputValue)
        return rv.outValue

    def _neck_share(self):
        """Share the rotation of the neck control out over the joints."""

        for i, inb in enumerate(self.neck_inb):
            bm = pm.createNode(
                "blendMatrix", n=self.getName("neck%s_share_bm" % i))
            # World matrices, from the rest frame of the neck to the neck
            # control, brought back into the rest frame below: node for node
            # what the source rig does.
            pm.connectAttr(
                self.neck_npo.worldMatrix[0], bm.inputMatrix)
            pm.connectAttr(
                self.neck_ctl.worldMatrix[0],
                bm.attr("target[0].targetMatrix"))
            pm.connectAttr(
                self._bias_weight(i), bm.attr("target[0].rotateWeight"))

            base = 1.0 if i == 0 else 0.0
            for w in ("translateWeight", "scaleWeight", "shearWeight"):
                bm.attr("target[0].%s" % w).set(base)

            # back into the space of the neck rest frame
            mm = pm.createNode(
                "multMatrix", n=self.getName("neck%s_share_mm" % i))
            pm.connectAttr(bm.outputMatrix, mm.matrixIn[0])
            pm.connectAttr(self.neck_npo.worldInverseMatrix[0], mm.matrixIn[1])

            dm = pm.createNode(
                "decomposeMatrix", n=self.getName("neck%s_share_dm" % i))
            pm.connectAttr(mm.matrixSum, dm.inputMatrix)

            pm.connectAttr(dm.outputRotate, inb.rotate)
            if i == 0:
                pm.connectAttr(dm.outputTranslate, inb.translate)
                pm.connectAttr(dm.outputScale, inb.scale)
                pm.connectAttr(dm.outputShear, inb.shear)

    def _head_global(self):
        """Blend the head orientation between the neck and the world."""

        # the world space seen from the head npo, rotation only
        mm = pm.createNode("multMatrix", n=self.getName("head_global_mm"))
        pm.connectAttr(self.world_space.worldMatrix[0], mm.matrixIn[0])
        pm.connectAttr(self.head_npo.worldInverseMatrix[0], mm.matrixIn[1])

        pick = pm.createNode("pickMatrix", n=self.getName("head_global_pick"))
        pm.connectAttr(mm.matrixSum, pick.inputMatrix)
        pick.useTranslate.set(False)
        pick.useScale.set(False)
        pick.useShear.set(False)

        weight = pm.createNode(
            "multDoubleLinear", n=self.getName("head_global_weight"))
        pm.connectAttr(self.global_att, weight.input1)
        weight.input2.set(0.1)

        bm = pm.createNode("blendMatrix", n=self.getName("head_global_bm"))
        pm.connectAttr(pick.outputMatrix, bm.attr("target[0].targetMatrix"))
        pm.connectAttr(weight.output, bm.attr("target[0].weight"))

        dm = pm.createNode("decomposeMatrix", n=self.getName("head_global_dm"))
        pm.connectAttr(bm.outputMatrix, dm.inputMatrix)
        pm.connectAttr(dm.outputRotate, self.head_global.rotate)

    def _head_twist(self):
        """Share the twist of the head out over the neck joints.

        The twist is the turn of the head control about its own X, seen from
        the head npo (Global included), read the swing-twist way: only the
        x and w of its quaternion. Neck joint i of N takes i / N of it about
        its own X, on top of its control, the way the source rig adds it to
        the offset of the orient constraint on its deform joints.
        """
        if not self.part_twist:
            return

        mm = pm.createNode("multMatrix", n=self.getName("head_twist_mm"))
        pm.connectAttr(self.head_ctl.worldMatrix[0], mm.matrixIn[0])
        pm.connectAttr(self.head_npo.worldInverseMatrix[0], mm.matrixIn[1])

        dm = pm.createNode("decomposeMatrix", n=self.getName("head_twist_dm"))
        pm.connectAttr(mm.matrixSum, dm.inputMatrix)

        # The source rig turns (x, 0, 0, w) into an angle with quatToEuler,
        # a plug-in node. composeMatrix + decomposeMatrix do the same with
        # nodes Maya always has.
        cm = pm.createNode("composeMatrix", n=self.getName("head_twist_cm"))
        cm.useEulerRotation.set(False)
        pm.connectAttr(dm.outputQuatX, cm.inputQuatX)
        pm.connectAttr(dm.outputQuatW, cm.inputQuatW)
        cm.inputQuatY.set(0)
        cm.inputQuatZ.set(0)

        angle = pm.createNode(
            "decomposeMatrix", n=self.getName("head_twist_angle_dm"))
        pm.connectAttr(cm.outputMatrix, angle.inputMatrix)

        n = float(self.division)
        for i, twist in enumerate(self.part_twist, 1):
            share = pm.createNode(
                "animBlendNodeAdditiveRotation",
                n=self.getName("neck%s_twist_share" % i))
            pm.connectAttr(angle.outputRotateX, share.inputAX)
            share.weightA.set(i / n)
            pm.connectAttr(share.outputX, twist.rotateX)

    # =====================================================
    # CONNECTOR
    # =====================================================
    def setRelation(self):
        """Set the relation beetween object from guide to rig"""
        n = self.division

        self.relatives["root"] = self.neck_inb[0]
        self.relatives["head"] = self.head_ctl
        self.relatives["end"] = self.end_npo

        self.controlRelatives["root"] = self.neck_ctl
        self.controlRelatives["head"] = self.head_ctl
        self.controlRelatives["end"] = self.head_ctl

        self.jointRelatives["root"] = 0
        self.jointRelatives["head"] = n
        self.jointRelatives["end"] = n + 1

        self.aliasRelatives["root"] = "neck"
        self.aliasRelatives["head"] = "head"
        self.aliasRelatives["end"] = "end"

    def connect_standard(self):
        """standard connection definition for the component"""
        self.parent.addChild(self.root)
