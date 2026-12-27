"""Component Simple Wing 01 module.

Shifter rebuild of the wing rig: a 2 bone IK/FK wing chain plus the feather
system. How many feathers each section has, and how many bones one feather
is made of, are component settings; every feather is placed by its own guide
locator.

The chain
---------
Five stations, from the body out::

    root      the wing base, driven by base_ctl (the "clavicle" of the wing)
    A         shoulder, the root of the IK/FK chain
    B         elbow
    C         wrist
    D         hand, the metacarpals, driven by hand_ctl

`A B C` are the two bones solved by mGear's `gear_ikfk2Bone`, so the wing
gets FK controls, an IK control with pole vector, stretch, soft IK and the
usual blend, exactly like the standard mGear limbs. `D` hangs off the wrist
on its own FK control.

The feathers
------------
Three sections, each spanning two stations::

    scapula     A -> B
    secondary   B -> C
    primary     C -> D

Every feather is placed by its own guide locator, `<section>Feather<i>`
(0 based, so the locator of `scapula_feather1` is `scapulaFeather0`): the
position of the locator is the base of the feather, its +Y axis the
direction the feather points at and its +X axis the roll around it.

`t`, how far along its section a feather sits, is the projection of the
locator on the line between the two stations, and the orientation of the
feather blends between the two aim controls of the section with the weight
`blendToRoot = 1 - t`. A locator that has not been touched sits at
`t = i / (n + 1)`, which is the layout of the reference rig, where 5
feathers land on 1/6, 2/6 ... 5/6 with the matching weights.

A guide with no feather locator at all - a template saved before they
existed - still builds: the whole layout falls back to that even spread.

Per station there is one aim control. Rotating it fans every feather that
listens to it::

    station_grp                    rides the chain (solver output)
      aim_npo / aim_ctl            rotate only, its +Y is the feather axis
      |  +- aim_tgt                target at the tip of the feather axis
      +- <section>_orient_<X>      aim constrained at aim_tgt of station X,
      |                            so its local rotation is the deviation of
      |                            that aim control, read in the station frame
      +- <section>_feather<i>_pos      point constrained along the section
            +- <section>_feather<i>_ori    rotation blended by blendToRoot,
                |                          and the offset of the feather base
                |                          from the line of the bone
                +- <section>_feather<i>_npo  rest fan direction of the feather
                    +- <section>_feather<i>_bend1   bend / sweep / twist
                        +- <section>_feather<i>_ctl -> joint
                            +- ..._bend2
                                +- ..._seg2_ctl -> joint
                                    +- ...

The two orient groups of a section share a parent, so their local rotations
are expressed in the same frame and blending them is meaningful. Both are
zero at the build pose: an aim control only ever adds a deviation, the rest
orientation of a feather comes from its own npo.

The far group of a section is point constrained to its aim control, so it
measures a direction at the far station while still reporting the rotation in
the near station frame. That is what makes the feathers of a section fan when
the joint at the far end bends.

`_pos` rides the line between the two stations, `_ori` carries whatever the
guide locator was moved off that line, so the feather turns around its own
base and the offset travels with the frame of the near station.

The bone chain
--------------
A feather is a chain of `<section>Segments` bones along its own +Y, each one
with a control of its own. Three channels on every aim control curl the
chains that listen to it::

    bend     up and down, around the wing normal
    sweep    side to side, in the plane of the wing
    twist    along the feather

A feather mixes the channels of the two aim controls of its section with
`blendToRoot`, exactly like it mixes their orientation, and shares the
result evenly over its bones: the channel is the angle of the tip of the
feather, and the chain bends into an arc. It lands on the `_bend<k>` groups,
never on the controls, so the animator can still add to it by hand.
"""

import math

import pymel.core as pm
from pymel.core import datatypes

from mgear.shifter import component

from mgear.core import (applyop, attribute, node, primitive, string,
                        transform, vector)


# the feather stations, from the body out, and the guide locator that places
# each of them
STATIONS = ("A", "B", "C", "D")
STATION_POS = {"A": "shoulder", "B": "elbow", "C": "wrist", "D": "hand"}

# the feather sections: name, station at the body end, station at the tip end
SECTIONS = (("scapula", "A", "B"),
            ("secondary", "B", "C"),
            ("primary", "C", "D"))

# setting that holds the feather count of each section
SECTION_COUNT = {"scapula": "scapulaFeathers",
                 "secondary": "secondaryFeathers",
                 "primary": "primaryFeathers"}

# setting that holds how many bones one feather of a section is made of
SECTION_SEGMENTS = {"scapula": "scapulaSegments",
                    "secondary": "secondarySegments",
                    "primary": "primarySegments"}

# guide locator that places each feather. Kept in sync with
# `guide.FEATHER_SECTIONS`; the index is 0 based, feather 1 of the rig is
# drawn by locator 0.
SECTION_LOC = {"scapula": "scapulaFeather#",
               "secondary": "secondaryFeather#",
               "primary": "primaryFeather#"}

# feather control icon, a leaf in the local XY plane pointing at +Y. Given in
# feather lengths, so it scales with the aim locators of the guide.
CTL_FEATHER = ((0.0, 0.0), (0.09, 0.12), (0.11, 0.42), (0.06, 0.78),
               (0.0, 1.0), (-0.06, 0.78), (-0.11, 0.42), (-0.09, 0.12))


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

        self.pos = {name: self.guide.pos[name] for name in
                    ("root", "shoulder", "elbow", "wrist", "hand",
                     "aimA", "aimB", "aimC", "aimD")}

        self.station_pos = {s: self.pos[STATION_POS[s]] for s in STATIONS}

        # ---------------------------------------------- wing plane
        # The normal is the axis the wing bends around. It comes from the
        # three chain positions, and falls back to the world up when the
        # chain is drawn straight.
        self.normal = self.getNormalFromPos(
            [self.pos["shoulder"], self.pos["elbow"], self.pos["wrist"]])
        if self.normal.length() < 1e-5:
            self.normal = datatypes.Vector(0, 1, 0)
        self.normal.normalize()

        # ---------------------------------------------- lengths
        self.length_base = vector.getDistance(self.pos["root"],
                                              self.pos["shoulder"])
        self.length0 = vector.getDistance(self.pos["shoulder"],
                                          self.pos["elbow"])
        self.length1 = vector.getDistance(self.pos["elbow"],
                                          self.pos["wrist"])
        self.length2 = vector.getDistance(self.pos["wrist"],
                                          self.pos["hand"])

        # ---------------------------------------------- feather axis
        # The aim locator of a station gives the direction the feathers of
        # that station point at, and how long they are.
        self.aim_dir = {}
        self.aim_len = {}
        for s in STATIONS:
            v = self.pos["aim" + s] - self.station_pos[s]
            if v.length() < 1e-5:
                v = self.normal ^ (self.pos["wrist"] - self.pos["shoulder"])
            self.aim_len[s] = max(v.length(), 1e-4)
            self.aim_dir[s] = v.normal()

        # Feather frame of every station: +Y down the feather axis, +X on the
        # wing normal. `negate` is not used here on purpose: the feather axis
        # is a direction read from the guide, and the guide is already
        # mirrored on the right side. Pose mirroring is left to the mirror
        # channels of the controls.
        self.aim_m = {
            s: transform.setMatrixPosition(
                transform.getRotationFromAxis(
                    self.aim_dir[s], self.normal, "yx", False),
                self.station_pos[s])
            for s in STATIONS}

        # ---------------------------------------------- build
        self._add_base()
        self._add_fk()
        self._add_ik()
        self._add_chain_out()
        self._add_stations()
        self._add_aims()

        self.feather_ctl = {}
        self.feather_npo = {}
        self.feather_ori = {}
        self.feather_pos = {}
        self.feather_ref = {}
        self.orient_grp = {}
        self.section_count = {}
        self.section_segments = {}
        self.feather = {}  # (section, i) -> where and how that feather sits
        self.feather_bend = {}    # (section, i) -> one group per bone
        self.feather_seg = {}     # (section, i) -> what drives each bone

        for name, near, far in SECTIONS:
            self._add_section(name, near, far)

        # ---------------------------------------------- joints
        self.jnt_pos.append([self.base_ctl, "base"])
        self.jnt_pos.append([self.station["A"], "shoulder"])
        self.jnt_pos.append([self.station["B"], "elbow"])
        self.jnt_pos.append([self.station["C"], "wrist"])
        self.jnt_pos.append([self.station["D"], "hand"])

        # The feathers hang off the joint of their own section station, and
        # the bones of one feather chain onto each other: a joint appended
        # with no parent given lands under the last one created.
        for name, near, far in SECTIONS:
            parent = {"A": "shoulder", "B": "elbow", "C": "wrist"}[near]
            for i in range(1, self.section_count[name] + 1):
                drivers = self.feather_seg[(name, i)]

                self.jnt_pos.append(
                    [drivers[0], "%s_feather%s" % (name, i), parent])

                for k in range(2, len(drivers) + 1):
                    self.jnt_pos.append(
                        [drivers[k - 1],
                         "%s_feather%s_seg%s" % (name, i, k)])

    # -----------------------------------------------------
    def _add_base(self):
        """Wing base control, it carries the whole module."""

        t = transform.getTransformLookingAt(
            self.pos["root"], self.pos["shoulder"], self.normal, "xz",
            self.negate)

        self.base_npo = primitive.addTransform(
            self.root, self.getName("base_npo"), t)

        self.base_ctl = self.addCtl(
            self.base_npo,
            "base_ctl",
            t,
            self.color_ik,
            "circle",
            w=self.length_base * 0.5 * self.settings["ctlSize"],
            ro=datatypes.Vector([0, math.pi * 0.5, 0]),
            degree=3,
            tp=self.parentCtlTag,
            guide_loc_ref="root")

        attribute.setKeyableAttributes(self.base_ctl)
        attribute.setInvertMirror(self.base_ctl, ["tx", "ty", "tz"])

        # root of the solved chain, everything the solver reads sits under it
        self.chain_root = primitive.addTransformFromPos(
            self.base_ctl, self.getName("chain_root"), self.pos["shoulder"])

    def _add_fk(self):
        """The three FK controls of the chain."""

        self.fk_npo = []
        self.fk_ctl = []

        chain = [("fk0", self.pos["shoulder"], self.pos["elbow"],
                  self.length0),
                 ("fk1", self.pos["elbow"], self.pos["wrist"], self.length1),
                 ("fk2", self.pos["wrist"], self.pos["hand"], self.length2)]

        parent = self.chain_root
        tag = self.parentCtlTag

        for name, start, end, length in chain:
            t = transform.getTransformLookingAt(
                start, end, self.normal, "xz", self.negate)

            npo = primitive.addTransform(
                parent, self.getName(name + "_npo"), t)

            ctl = self.addCtl(
                npo,
                name + "_ctl",
                t,
                self.color_fk,
                "cube",
                w=length,
                h=self.size * 0.1 * self.settings["ctlSize"],
                d=self.size * 0.1 * self.settings["ctlSize"],
                po=datatypes.Vector(0.5 * length * self.n_factor, 0, 0),
                tp=tag)

            attribute.setKeyableAttributes(
                ctl, ["tx", "ty", "tz", "ro", "rx", "ry", "rz", "sx"])
            attribute.setInvertMirror(ctl, ["tx", "ty", "tz"])

            self.fk_npo.append(npo)
            self.fk_ctl.append(ctl)
            parent = ctl
            tag = ctl

    def _add_ik(self):
        """Pole vector and IK control."""

        # up vector, off the elbow on the bend side of the chain
        v = self.pos["wrist"] - self.pos["shoulder"]
        v = self.normal ^ v
        v.normalize()
        v *= self.size * 0.5
        v += self.pos["elbow"]

        self.upv_cns = primitive.addTransformFromPos(
            self.root, self.getName("upv_cns"), v)

        self.upv_ctl = self.addCtl(
            self.upv_cns,
            "upv_ctl",
            transform.getTransform(self.upv_cns),
            self.color_ik,
            "diamond",
            w=self.size * 0.12 * self.settings["ctlSize"],
            tp=self.parentCtlTag)

        attribute.setKeyableAttributes(self.upv_ctl, self.t_params)
        attribute.setInvertMirror(self.upv_ctl, ["tx"])

        # IK control, aligned with the last FK control so the blend is clean
        m = transform.getTransformLookingAt(
            self.pos["wrist"], self.pos["hand"], self.normal, "xz",
            self.negate)

        self.ik_cns = primitive.addTransform(
            self.root, self.getName("ik_cns"), m)

        self.ik_ctl = self.addCtl(
            self.ik_cns,
            "ik_ctl",
            m,
            self.color_ik,
            "cube",
            w=self.size * 0.15 * self.settings["ctlSize"],
            h=self.size * 0.15 * self.settings["ctlSize"],
            d=self.size * 0.15 * self.settings["ctlSize"],
            tp=self.upv_ctl)

        attribute.setKeyableAttributes(self.ik_ctl)
        attribute.setInvertMirror(self.ik_ctl, ["tx", "ry", "rz"])

        self.ik_ref = primitive.addTransform(
            self.ik_ctl, self.getName("ik_ref"), m)
        self.fk_ref = primitive.addTransform(
            self.fk_ctl[2], self.getName("fk_ref"), m)

    def _add_chain_out(self):
        """The four outputs of the ikfk2bone solver."""

        self.bone0 = primitive.addTransform(
            self.chain_root, self.getName("bone0"),
            transform.getTransform(self.fk_ctl[0]))

        self.bone1 = primitive.addTransform(
            self.chain_root, self.getName("bone1"),
            transform.getTransform(self.fk_ctl[1]))

        self.ctrn_loc = primitive.addTransformFromPos(
            self.chain_root, self.getName("ctrn_loc"), self.pos["elbow"])

        self.eff_loc = primitive.addTransformFromPos(
            self.chain_root, self.getName("eff_loc"), self.pos["wrist"])

    def _add_stations(self):
        """One group per station, riding the solved chain.

        The solver outputs carry the bone lengths in their scale, so the
        stations are parent constrained to them rather than parented under
        them: the feathers keep their size when the wing stretches, they only
        travel with it. The offset of the constraint is kept, which also
        means the station frames below do not have to guess what the solver
        writes into its outputs at the build pose.
        """
        self.station = {}

        for s, start, end in (("A", self.pos["shoulder"], self.pos["elbow"]),
                              ("B", self.pos["elbow"], self.pos["wrist"]),
                              ("C", self.pos["wrist"], self.pos["hand"])):
            m = transform.getTransformLookingAt(
                start, end, self.normal, "xz", self.negate)
            self.station[s] = primitive.addTransform(
                self.chain_root, self.getName("station" + s), m)

        # the hand segment: its own FK control under the wrist station
        m = transform.getTransformLookingAt(
            self.pos["wrist"], self.pos["hand"], self.normal, "xz",
            self.negate)

        self.hand_npo = primitive.addTransform(
            self.station["C"], self.getName("hand_npo"), m)

        self.hand_ctl = self.addCtl(
            self.hand_npo,
            "hand_ctl",
            m,
            self.color_fk,
            "cube",
            w=self.length2,
            h=self.size * 0.1 * self.settings["ctlSize"],
            d=self.size * 0.1 * self.settings["ctlSize"],
            po=datatypes.Vector(0.5 * self.length2 * self.n_factor, 0, 0),
            tp=self.fk_ctl[2])

        attribute.setKeyableAttributes(
            self.hand_ctl, ["ro", "rx", "ry", "rz"])
        attribute.setInvertMirror(self.hand_ctl, ["tx", "ty", "tz"])

        m = transform.setMatrixPosition(
            transform.getTransform(self.hand_ctl), self.pos["hand"])
        self.station["D"] = primitive.addTransform(
            self.hand_ctl, self.getName("stationD"), m)

    def _add_aims(self):
        """One aim control per station, the fan handle of its feathers."""

        self.aim_npo = {}
        self.aim_ctl = {}
        self.aim_tgt = {}

        for s in STATIONS:
            m = self.aim_m[s]
            length = self.aim_len[s] * self.settings["featherCtlSize"]

            self.aim_npo[s] = primitive.addTransform(
                self.station[s], self.getName("aim%s_npo" % s), m)

            # a stick standing along the feather axis, same as the reference
            # rig: it reads as "this is where the feathers point"
            width = length * 0.06
            self.aim_ctl[s] = self.addCtl(
                self.aim_npo[s],
                "aim%s_ctl" % s,
                m,
                self.color_ik,
                "cube",
                w=width,
                h=length,
                d=width,
                po=datatypes.Vector(0, length * 0.5, 0),
                tp=self.parentCtlTag,
                guide_loc_ref="aim" + s)

            attribute.setKeyableAttributes(self.aim_ctl[s], self.r_params)
            attribute.setInvertMirror(self.aim_ctl[s], ["ry", "rz"])

            # what the orient groups aim at
            self.aim_tgt[s] = primitive.addTransform(
                self.aim_ctl[s], self.getName("aim%s_tgt" % s),
                transform.setMatrixPosition(
                    m, self.station_pos[s] + self.aim_dir[s] * self.aim_len[s]))

        # ---------------------------------------------- auto orient
        # Two carriers of the rest orientation of aim B, one under each of
        # its neighbours. Orient constraining aim B to those needs no offset,
        # so the build pose is reproduced whatever the weights are, and each
        # neighbour passes on its own deviation. An offset constraint
        # straight on the neighbour controls would not: an orient constraint
        # keeps one offset for all of its targets, so changing the weights
        # would tilt the rest pose.
        self.aimB_rest = primitive.addTransform(
            self.station["B"], self.getName("aimB_rest"), self.aim_m["B"])

        self.aimB_driver = {}
        for s in ("A", "C"):
            self.aimB_driver[s] = primitive.addTransform(
                self.aim_ctl[s], self.getName("aimB_driver" + s),
                self.aim_m["B"])

    # -----------------------------------------------------
    def _add_section(self, name, near, far):
        """Build one feather section between two stations."""

        count = max(int(self.settings[SECTION_COUNT[name]]), 0)
        self.section_count[name] = count
        self.section_segments[name] = max(
            int(self._guide_setting(SECTION_SEGMENTS[name], 1)), 1)
        self._read_feathers(name, near, far, count)

        station = self.station[near]
        station_m = transform.getTransform(station)

        # the two orient groups. Their rest orientation is the station one,
        # so their local rotation is zero at the build pose and reads as the
        # deviation of the aim control they follow.
        for s in (near, far):
            m = transform.setMatrixPosition(station_m, self.station_pos[s])
            self.orient_grp[(name, s)] = primitive.addTransform(
                station, self.getName("%s_orient%s" % (name, s)), m)

        if not count:
            return

        for i in range(1, count + 1):
            self._add_feather(name, near, far, i, station, station_m)

    def _guide_setting(self, name, default):
        """A setting a guide may be too old to carry.

        `self.settings` is the parameter definition dictionary, so it always
        answers with the current default of the component, even for a guide
        that was drawn before the parameter existed. Reading the attribute
        off the guide root instead is what tells the two apart: an old guide
        keeps the old behaviour until it is updated, rather than silently
        building three times the joints it used to.
        """
        root = getattr(self.guide, "root", None)

        try:
            if root is not None and root.hasAttr(name):
                return root.attr(name).get()
            if root is not None:
                return default
        except Exception:
            pass

        return self.settings.get(name, default)

    def _read_feathers(self, name, near, far, count):
        """Where every feather of a section sits, from its guide locator.

        The locator gives the base of the feather with its position, the
        direction it points at with its +Y axis, the roll around that
        direction with its +X axis and, if it was scaled, the length of the
        feather with the size of that +Y axis.

        `t` is the projection of the base on the line between the two
        stations: a feather dragged towards the far station listens to the
        far aim control that much more, and its point constraint slides that
        much further out. Whatever is left, the distance from that line, is
        kept as an offset carried in the frame of the near station.

        Without a locator - an old guide, or a count raised on a guide that
        was never redrawn - the feather falls back to the even spread of the
        reference rig.
        """
        p_near = self.station_pos[near]
        p_far = self.station_pos[far]
        seg = p_far - p_near
        seg_len2 = max(seg * seg, 1e-8)

        # the guide can be scaled as a whole, and the aim lengths already
        # carry that scale. Only what the locator was scaled by on top of it
        # is a per feather length.
        root_m = self.guide.tra.get("root")
        root_scale = _matrix_scale(root_m, 1) if root_m is not None else 1.0

        # locators are read from 0 up and stop at the first hole, the same
        # way shifter loads them
        present = 0
        while string.replaceSharpWithPadding(
                SECTION_LOC[name], present) in self.guide.tra:
            present += 1
        present = min(present, count)

        if 0 < present < count:
            pm.displayWarning(
                "%s: the %s section has %s feathers but only %s guide "
                "locators. The rest is spread over what is left of the "
                "section; redraw the guide (Update Guide, or change the "
                "count in the settings) to place them."
                % (self.fullName, name, count, present))

        last_t = 0.0
        anchor = None  # t of the last feather that does have a locator

        for i in range(1, count + 1):
            m = None
            if i <= present:
                m = self.guide.tra.get(
                    string.replaceSharpWithPadding(SECTION_LOC[name], i - 1))

            if m is not None:
                pos = _matrix_pos(m)
                f_dir = _matrix_axis(m, 1)
                up = _matrix_axis(m, 0)
                scale = _matrix_scale(m, 1) / root_scale
                t = min(max(((pos - p_near) * seg) / seg_len2, 0.0), 1.0)

                # A mirrored guide carries left handed matrices: its +X is
                # the mirror of the left side one, which points against the
                # normal of the right wing. Flipping it back keeps an
                # untouched locator exactly on the wing plane and a rolled
                # one rolled the mirrored way (NOTES.md 2.3.9).
                if _is_mirrored(m):
                    up = up * -1.0
            else:
                # No locator for this one. What is left of the section is
                # shared evenly by the feathers that have none, so they stay
                # in order behind the ones that do. With no locator at all
                # this is exactly the old `i / (n + 1)` spread.
                if anchor is None:
                    anchor = last_t
                span = count - present + 1
                t = anchor + (1.0 - anchor) * (i - present) / float(span)
                pos = vector.linearlyInterpolate(p_near, p_far, t)
                f_dir = _nlerp(self.aim_dir[near], self.aim_dir[far], t)
                up = self.normal
                scale = 1.0

            last_t = t

            # a degenerate frame: the feather points along the up axis, and
            # there is no plane left to build a rotation from. Can only come
            # from an aim locator standing on the wing normal.
            if (f_dir ^ up).length() < 1e-4:
                up = seg.normal() if seg.length() > 1e-6 \
                    else datatypes.Vector(1, 0, 0)
                if (f_dir ^ up).length() < 1e-4:
                    up = datatypes.Vector(0, 0, 1)

            f_len = ((1.0 - t) * self.aim_len[near]
                     + t * self.aim_len[far]) * scale

            self.feather[(name, i)] = {
                "t": t,
                "pos": pos,
                "line": vector.linearlyInterpolate(p_near, p_far, t),
                "dir": f_dir,
                "up": up,
                "len": max(f_len, 1e-4),
            }

    def _add_feather(self, name, near, far, i, station, station_m):
        """One feather: position along the section, rest fan, control."""

        data = self.feather[(name, i)]
        label = "%s_feather%s" % (name, i)

        pos = data["pos"]
        f_len = data["len"]

        m_fan = transform.setMatrixPosition(
            transform.getRotationFromAxis(data["dir"], data["up"], "yx",
                                          False),
            pos)

        # position group: constrained between the two stations, see
        # _feather_operators. It rides the line of the bone, never the
        # offset of the feather.
        self.feather_pos[(name, i)] = primitive.addTransform(
            station, self.getName(label + "_pos"),
            transform.setMatrixPosition(station_m, data["line"]))

        # The blended aim rotation lands here, so it stays zero at rest and
        # is applied in the station frame. Sitting on the base of the
        # feather rather than on the line of the bone, its local translation
        # is the offset of the guide locator and the fan turns around the
        # base of the feather.
        self.feather_ori[(name, i)] = primitive.addTransform(
            self.feather_pos[(name, i)], self.getName(label + "_ori"),
            transform.setMatrixPosition(station_m, pos))

        # rest fan of this feather
        self.feather_npo[(name, i)] = primitive.addTransform(
            self.feather_ori[(name, i)], self.getName(label + "_npo"), m_fan)

        # ------------------------------------------------ the bone chain
        # A feather is a chain of `segments` bones along its own +Y. Every
        # bone hangs under a group of its own, and those groups are what the
        # bend, sweep and twist channels of the aim controls rotate: the
        # controls stay clean for the animator, and the same angle on every
        # group curls the feather into an arc.
        segments = self.section_segments[name]
        seg_len = f_len / float(segments)
        seg_ctls = self._guide_setting("segmentCtls", True)

        ctl_size = (f_len if segments == 1 else seg_len) \
            * self.settings["featherCtlSize"]

        self.feather_bend[(name, i)] = []
        self.feather_seg[(name, i)] = []

        parent = self.feather_npo[(name, i)]
        tag = self.aim_ctl[near]

        for k in range(1, segments + 1):
            m_seg = transform.setMatrixPosition(
                m_fan, pos + data["dir"] * (seg_len * (k - 1)))

            bend = primitive.addTransform(
                parent, self.getName("%s_bend%s" % (label, k)), m_seg)
            self.feather_bend[(name, i)].append(bend)

            if k == 1:
                # the base control, the handle of the whole feather
                ctl = self.addCtl(
                    bend,
                    label + "_ctl",
                    m_seg,
                    self.color_fk,
                    "circle",
                    w=ctl_size * 0.22,
                    degree=3,
                    tp=tag,
                    mirrorConf=[0, 0, 0, 0, 1, 1, 0, 0, 0])

                if not self._has_stored_shape(ctl):
                    _feather_shape(ctl, ctl_size)

                attribute.setKeyableAttributes(ctl)
                self.feather_ctl[(name, i)] = ctl

            elif seg_ctls:
                # one small ring per bone, the way the reference rig drew
                # its feather controls
                ctl = self.addCtl(
                    bend,
                    "%s_seg%s_ctl" % (label, k),
                    m_seg,
                    self.color_fk,
                    "circle",
                    w=ctl_size * 0.3,
                    degree=3,
                    tp=tag,
                    mirrorConf=[0, 0, 0, 0, 1, 1, 0, 0, 0])

                attribute.setKeyableAttributes(ctl, self.r_params)

            else:
                # no control on this bone, the group drives the joint
                ctl = bend

            self.feather_seg[(name, i)].append(ctl)
            parent = ctl
            tag = ctl if ctl.getShapes() else tag

        # Rest position of the feather, rigid in the frame of its own
        # station. It is the target the base falls back on when the feathers
        # are told not to follow the section, see _section_operators. Like
        # `_pos`, it is on the line of the bone: the offset of the feather is
        # added below it, by `_ori`.
        self.feather_ref[(name, i)] = primitive.addTransform(
            station, self.getName(label + "_ref"),
            transform.setMatrixPosition(station_m, data["line"]))

    def _has_stored_shape(self, ctl):
        """True when addCtl restored a control shape saved in the guide."""
        buffer_name = ctl.name().split("|")[-1] + "_controlBuffer"
        return buffer_name in self.rig.guide.controllers

    # =====================================================
    # ATTRIBUTES
    # =====================================================
    def addAttributes(self):
        """Create the anim and setup rig attributes for the component"""

        # ---------------------------------------------- chain
        self.blend_att = self.addAnimParam(
            "blend", "Fk/Ik Blend", "double", self.settings["blend"], 0, 1)

        self.roll_att = self.addAnimParam(
            "roll", "Roll", "double", 0, -180, 180)

        self.scale_att = self.addAnimParam(
            "ikscale", "Scale", "double", 1, 0.001, 99)

        self.maxstretch_att = self.addAnimParam(
            "maxstretch", "Max Stretch", "double",
            self.settings["maxstretch"], 1, 99)

        self.slide_att = self.addAnimParam(
            "slide", "Slide", "double", 0.5, 0, 1)

        self.softness_att = self.addAnimParam(
            "softness", "Softness", "double", 0, 0, 1)

        self.reverse_att = self.addAnimParam(
            "reverse", "Reverse", "double", 0, 0, 1)

        # ---------------------------------------------- feathers
        # The middle aim control can average the two around it, so the fan
        # stays smooth across the elbow without animating it by hand. Only
        # one station gets it: chaining the interior stations to each other
        # would build a cycle.
        self.autoOrient_att = self.addAnimParam(
            "autoOrient", "Auto Orient Aim B", "double",
            self.settings["autoOrient"], 0, 1)

        # ---------------------------------------------- feather chains
        # Three channels on every aim control, curling the bone chain of the
        # feathers that listen to it. They are angles for the tip of the
        # feather: every bone takes an even share of them, so the feather
        # bends into an arc.
        #
        # On the right wing the frame of a feather is the mirror of the left
        # one, so bend and twist are negated when they are wired in: a
        # positive Bend lifts the feather on both wings, a positive Twist
        # turns it the same way round.
        self.aim_bend_att = {}
        self.aim_sweep_att = {}
        self.aim_twist_att = {}

        for s in STATIONS:
            ctl = self.aim_ctl[s]

            self.aim_bend_att[s] = attribute.addAttribute(
                ctl, "bend", "double", 0.0, niceName="Bend Up / Down",
                keyable=True, minValue=-360.0, maxValue=360.0)

            self.aim_sweep_att[s] = attribute.addAttribute(
                ctl, "sweep", "double", 0.0, niceName="Sweep Side",
                keyable=True, minValue=-360.0, maxValue=360.0)

            self.aim_twist_att[s] = attribute.addAttribute(
                ctl, "twist", "double", 0.0, niceName="Twist",
                keyable=True, minValue=-360.0, maxValue=360.0)

        # per feather fan weight, on the feather control itself. It starts on
        # where the guide put the feather along its section.
        self.blend_root_att = {}
        for name, near, far in SECTIONS:
            count = self.section_count[name]
            for i in range(1, count + 1):
                t = self.feather[(name, i)]["t"]
                self.blend_root_att[(name, i)] = attribute.addAttribute(
                    self.feather_ctl[(name, i)],
                    "blendToRoot",
                    "double",
                    1.0 - t,
                    niceName="Blend To Root",
                    keyable=True,
                    minValue=0.0,
                    maxValue=1.0)

    # =====================================================
    # OPERATORS
    # =====================================================
    def addOperators(self):
        """Create operators and set the relations for the component rig"""

        self._chain_operators()
        self._aim_operators()

        for name, near, far in SECTIONS:
            self._section_operators(name, near, far)

    # -----------------------------------------------------
    def _chain_operators(self):
        """The 2 bone IK/FK solver and the station outputs."""

        # visibility
        fkvis_node = node.createReverseNode(self.blend_att)
        for ctl in self.fk_ctl:
            for shp in ctl.getShapes():
                pm.connectAttr(fkvis_node + ".outputX", shp.attr("visibility"))
        for ctl in (self.upv_ctl, self.ik_ctl):
            for shp in ctl.getShapes():
                pm.connectAttr(self.blend_att, shp.attr("visibility"))

        attribute.setRotOrder(self.fk_ctl[0], "XZY")
        attribute.setRotOrder(self.fk_ctl[1], "XYZ")
        attribute.setRotOrder(self.fk_ctl[2], "YZX")
        attribute.setRotOrder(self.ik_ctl, "XYZ")

        out = [self.bone0, self.bone1, self.ctrn_loc, self.eff_loc]
        o_node = applyop.gear_ikfk2bone_op(out,
                                           self.chain_root,
                                           self.ik_ref,
                                           self.upv_ctl,
                                           self.fk_ctl[0],
                                           self.fk_ctl[1],
                                           self.fk_ref,
                                           self.length0,
                                           self.length1,
                                           self.negate)

        pm.connectAttr(self.blend_att, o_node + ".blend")
        node.createMulNode(self.roll_att, -1 if self.negate else 1,
                           o_node + ".roll")
        pm.connectAttr(self.scale_att, o_node + ".scaleA")
        pm.connectAttr(self.scale_att, o_node + ".scaleB")
        pm.connectAttr(self.maxstretch_att, o_node + ".maxstretch")
        pm.connectAttr(self.slide_att, o_node + ".slide")
        pm.connectAttr(self.softness_att, o_node + ".softness")
        pm.connectAttr(self.reverse_att, o_node + ".reverse")

        # Stations ride the solver outputs. A parent constraint with its
        # offset kept kills two birds: the bone scale of the outputs does not
        # reach the feathers, and the build pose is preserved whatever the
        # solver writes into the outputs.
        for s, driver in (("A", self.bone0),
                          ("B", self.bone1),
                          ("C", self.eff_loc)):
            cns = pm.parentConstraint(
                driver, self.station[s], maintainOffset=True)
            pm.rename(cns, self.getName("station%s_cns" % s))

    # -----------------------------------------------------
    def _aim_operators(self):
        """Auto orient of the interior aim control."""

        # Aim B averages the deviation of A and C. Its own rest orientation
        # is the third target, so the channel reads as an amount of auto
        # orient rather than as a space switch.
        cns = pm.orientConstraint(
            self.aimB_rest,
            self.aimB_driver["A"],
            self.aimB_driver["C"],
            self.aim_npo["B"],
            maintainOffset=False)
        cns.interpType.set(2)
        pm.rename(cns, self.getName("autoOrient_cns"))

        weights = pm.orientConstraint(cns, q=True, weightAliasList=True)
        rev = pm.createNode("reverse", n=self.getName("autoOrient_rev"))
        pm.connectAttr(self.autoOrient_att, rev.attr("inputX"))
        pm.connectAttr(rev.attr("outputX"), weights[0])
        pm.connectAttr(self.autoOrient_att, weights[1])
        pm.connectAttr(self.autoOrient_att, weights[2])

    # -----------------------------------------------------
    def _section_operators(self, name, near, far):
        """Aim the orient groups and drive the feathers of one section."""

        station_m = transform.getTransform(self.station[near])

        for s in (near, far):
            grp = self.orient_grp[(name, s)]

            # The far group has to sit on its own station: an aim constraint
            # reads the direction from the constrained object to the target,
            # so measuring the far axis from the near station would mix in
            # the distance between the two.
            if s != near:
                pm.pointConstraint(self.aim_ctl[s], grp, maintainOffset=False)

            # aim and up axis of the station, in the local frame of the group
            aim_v = _in_frame(self.aim_dir[s], station_m)
            up_v = _in_frame(self.normal, station_m)

            cns = pm.aimConstraint(
                self.aim_tgt[s], grp,
                aimVector=aim_v,
                upVector=up_v,
                worldUpType="objectrotation",
                worldUpVector=(1, 0, 0),
                worldUpObject=self.aim_ctl[s],
                maintainOffset=False)
            pm.rename(cns, self.getName("%s_orient%s_cns" % (name, s)))

        follow = self.settings["featherFollow"]

        for i in range(1, self.section_count[name] + 1):
            t = self.feather[(name, i)]["t"]

            # Base position, from three targets that all agree at the build
            # pose, so the rest position holds whatever the weights are:
            #   - the rest point, rigid in the frame of the near station
            #   - the two station positions, weighted by where the feather
            #     sits along the section
            # With `featherFollow` at 1 the base is the plain interpolation
            # of the two station points, so it slides along the wing when it
            # bends or stretches. Only their positions are read, not their
            # frames: a station that just rotates must not drag the feathers
            # off the line of the bone.
            cns = pm.pointConstraint(
                self.feather_ref[(name, i)],
                self.station[near],
                self.station[far],
                self.feather_pos[(name, i)],
                maintainOffset=False)
            weights = pm.pointConstraint(cns, q=True, weightAliasList=True)
            weights[0].set(1.0 - follow)
            weights[1].set((1.0 - t) * follow)
            weights[2].set(t * follow)

            # orientation: the two aim deviations, blended by blendToRoot
            blend = pm.createNode(
                "pairBlend", n=self.getName("%s_feather%s_blend" % (name, i)))
            blend.attr("rotInterpolation").set(1)
            pm.connectAttr(self.orient_grp[(name, far)].attr("rotate"),
                           blend.attr("inRotate1"))
            pm.connectAttr(self.orient_grp[(name, near)].attr("rotate"),
                           blend.attr("inRotate2"))
            pm.connectAttr(self.blend_root_att[(name, i)],
                           blend.attr("weight"))
            pm.connectAttr(blend.attr("outRotate"),
                           self.feather_ori[(name, i)].attr("rotate"))

            self._feather_chain_operators(name, near, far, i)

    # -----------------------------------------------------
    def _feather_chain_operators(self, name, near, far, i):
        """Wire the bend, sweep and twist of the aim controls into a feather.

        The two aim controls of the section are mixed with `blendToRoot`,
        the same weight the fan uses: the closer an aim control is to the
        feather the more of its bend the feather takes, and the sections
        meet without a jump. What comes out is shared evenly by the bones of
        the chain, so the channel reads as the angle of the tip.
        """
        bends = self.feather_bend[(name, i)]
        segments = len(bends)
        n_factor = -1.0 if self.negate else 1.0

        blend = pm.createNode(
            "blendColors",
            n=self.getName("%s_feather%s_chainBlend" % (name, i)))

        for s, color in ((near, "color1"), (far, "color2")):
            pm.connectAttr(self.aim_sweep_att[s], blend.attr(color + "R"))
            pm.connectAttr(self.aim_twist_att[s], blend.attr(color + "G"))
            pm.connectAttr(self.aim_bend_att[s], blend.attr(color + "B"))

        pm.connectAttr(self.blend_root_att[(name, i)], blend.attr("blender"))

        # the share of one bone, with the axis of the feather frame each
        # channel belongs to: X is the wing normal, Y the feather itself and
        # Z the axis across it
        share = pm.createNode(
            "multiplyDivide",
            n=self.getName("%s_feather%s_chainShare" % (name, i)))
        share.attr("input2X").set(1.0 / segments)
        share.attr("input2Y").set(n_factor / segments)
        share.attr("input2Z").set(-n_factor / segments)

        pm.connectAttr(blend.attr("output"), share.attr("input1"))

        for grp in bends:
            pm.connectAttr(share.attr("outputX"), grp.attr("rotateX"))
            pm.connectAttr(share.attr("outputY"), grp.attr("rotateY"))
            pm.connectAttr(share.attr("outputZ"), grp.attr("rotateZ"))

    # =====================================================
    # CONNECTOR
    # =====================================================
    def setRelation(self):
        """Set the relation beetween object from guide to rig"""

        self.relatives["root"] = self.base_ctl
        self.relatives["shoulder"] = self.station["A"]
        self.relatives["elbow"] = self.station["B"]
        self.relatives["wrist"] = self.station["C"]
        self.relatives["hand"] = self.station["D"]

        self.controlRelatives["root"] = self.base_ctl
        self.controlRelatives["shoulder"] = self.fk_ctl[0]
        self.controlRelatives["elbow"] = self.fk_ctl[1]
        self.controlRelatives["wrist"] = self.fk_ctl[2]
        self.controlRelatives["hand"] = self.hand_ctl

        for s in STATIONS:
            self.relatives["aim" + s] = self.aim_ctl[s]
            self.controlRelatives["aim" + s] = self.aim_ctl[s]

        self.jointRelatives["root"] = 0
        self.jointRelatives["shoulder"] = 1
        self.jointRelatives["elbow"] = 2
        self.jointRelatives["wrist"] = 3
        self.jointRelatives["hand"] = 4
        self.jointRelatives["aimA"] = 1
        self.jointRelatives["aimB"] = 2
        self.jointRelatives["aimC"] = 3
        self.jointRelatives["aimD"] = 4

        self.aliasRelatives["root"] = "base"
        self.aliasRelatives["shoulder"] = "shoulder"
        self.aliasRelatives["elbow"] = "elbow"
        self.aliasRelatives["wrist"] = "wrist"
        self.aliasRelatives["hand"] = "hand"

        # the feather locators, so a component can be parented to a feather.
        # The joint index follows the order the joints were appended in
        # addObjects: base, the four chain joints, then every feather with
        # all of its bones.
        index = 5
        for name, near, far in SECTIONS:
            segments = self.section_segments[name]
            for i in range(1, self.section_count[name] + 1):
                loc = string.replaceSharpWithPadding(SECTION_LOC[name], i - 1)
                label = "%s_feather%s" % (name, i)

                self.relatives[loc] = self.feather_ctl[(name, i)]
                self.controlRelatives[loc] = self.feather_ctl[(name, i)]
                self.jointRelatives[loc] = index
                self.aliasRelatives[loc] = label
                index += segments

    def connect_standard(self):
        """standard connection definition for the component"""
        self.parent.addChild(self.root)


##########################################################
# HELPERS
##########################################################


def _nlerp(v0, v1, t):
    """Normalized linear interpolation of two directions."""
    v = v0 * (1.0 - t) + v1 * t
    if v.length() < 1e-5:
        return datatypes.Vector(v0)
    return v.normal()


def _matrix_pos(m):
    """Position of a matrix, as a vector."""
    return datatypes.Vector(m[3][0], m[3][1], m[3][2])


def _matrix_axis(m, i):
    """One axis of a matrix, normalized."""
    v = datatypes.Vector(m[i][0], m[i][1], m[i][2])
    if v.length() < 1e-6:
        return datatypes.Vector(0, 1, 0)
    return v.normal()


def _matrix_scale(m, i):
    """Length of one axis of a matrix: the scale on that axis."""
    v = datatypes.Vector(m[i][0], m[i][1], m[i][2])
    return max(v.length(), 1e-4)


def _is_mirrored(m):
    """True when a matrix is left handed, as a mirrored guide is."""
    x = _matrix_axis(m, 0)
    y = _matrix_axis(m, 1)
    z = _matrix_axis(m, 2)
    return ((x ^ y) * z) < 0.0


def _in_frame(v, m):
    """A world direction, expressed in the frame of a matrix."""
    rot = transform.setMatrixPosition(m, datatypes.Vector(0, 0, 0))
    out = datatypes.Vector(v) * rot.inverse()
    out.normalize()
    return [out.x, out.y, out.z]


def _feather_shape(ctl, length):
    """Reshape a control curve into a leaf pointing at the local +Y.

    Shifter has no feather icon, so the control is created with the circle
    icon and its curve is replaced in place. Replacing keeps the shape node
    itself, and with it the color, the naming and the x-ray connection that
    `addCtl` already set up.
    """
    points = [(x * length, y * length, 0.0) for x, y in CTL_FEATHER]
    points.append(points[0])

    for shape in ctl.getShapes():
        pm.curve(shape.name(), replace=True, degree=1, periodic=True,
                 point=points, knot=list(range(len(points))))
