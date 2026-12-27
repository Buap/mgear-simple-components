"""Guide Simple Wing 01 module"""

from functools import partial

import pymel.core as pm
from pymel.core import datatypes

from mgear.shifter.component import guide
from mgear.core import icon, pyqt, string, transform, vector
from mgear.vendor.Qt import QtWidgets, QtCore

from maya.app.general.mayaMixin import MayaQWidgetDockableMixin
from maya.app.general.mayaMixin import MayaQDockWidget

from . import settingsUI as sui


# guide info
AUTHOR = "Based on the reference wing rig"
URL = ""
EMAIL = ""
VERSION = [1, 1, 0]
TYPE = "simple_wing_01"
NAME = "wing"
DESCRIPTION = (
    "Wing rig: a 2 bone IK/FK chain with a hand segment, plus three "
    "sections of feathers.\n\n"
    "Locators:\n"
    "  - root : the wing base, on the body\n"
    "  - shoulder / elbow / wrist : the IK/FK chain\n"
    "  - hand : the metacarpals, the tip of the wing bones\n"
    "  - aimA .. aimD : the feather axis of each station. Their DIRECTION "
    "from the station sets which way the feathers point by default, their "
    "DISTANCE sets the feather length used for the control icons.\n"
    "  - <section>Feather0 .. N : one locator per feather. Its POSITION is "
    "the base of the feather, its +Y axis the direction the feather points "
    "at and its +X axis the roll around that direction.\n\n"
    "How many feathers each section gets, and how many bones one feather is "
    "made of, are asked when the component is created and can be changed in "
    "the component settings: the feather locators are added and removed with "
    "the counts.\n\n"
    "A feather of more than one bone is a chain. The bend, sweep and twist "
    "channels of the aim controls curl those chains, each feather taking the "
    "mix of the two aim controls of its section."
)


# ---------------------------------------------------------------------------
# The feather sections. Every one of them spans two stations and owns a
# variable number of feather locators, named with the shifter '#' convention
# (the index starts at 0, so feather 1 of the rig is drawn by locator 0).
# ---------------------------------------------------------------------------
class FeatherSection(object):

    AIM_OF = {"shoulder": "aimA", "elbow": "aimB",
              "wrist": "aimC", "hand": "aimD"}

    def __init__(self, name, near, far, count_param, segment_param, pattern):
        self.name = name
        self.near = near          # guide locator at the body end
        self.far = far            # guide locator at the tip end
        self.count_param = count_param
        self.segment_param = segment_param
        self.pattern = pattern

    def loc_name(self, i):
        """Name of the locator that draws feather `i` (0 based)."""
        return string.replaceSharpWithPadding(self.pattern, i)


FEATHER_SECTIONS = (
    FeatherSection("scapula", "shoulder", "elbow",
                   "scapulaFeathers", "scapulaSegments", "scapulaFeather#"),
    FeatherSection("secondary", "elbow", "wrist",
                   "secondaryFeathers", "secondarySegments",
                   "secondaryFeather#"),
    FeatherSection("primary", "wrist", "hand",
                   "primaryFeathers", "primarySegments", "primaryFeather#"),
)

# the locators the sections are measured from
CHAIN_LOCS = ("shoulder", "elbow", "wrist", "hand")
AIM_LOCS = ("aimA", "aimB", "aimC", "aimD")

# display color and size of a feather locator
FEATHER_LOC_COLOR = 14
FEATHER_LOC_WIDTH = 0.25

# how far a feather locator may be from its default before it counts as
# placed by hand and is left alone when the feather count changes
EDITED_TOLERANCE = 1e-3

# attribute a feather locator carries while it is still on the layout the
# component gave it
AUTO_PLACED_ATTR = "autoPlaced"

# name tail of the curve shape that draws the feather axis inside a locator
AXIS_SHAPE_SUFFIX = "_featherAxisShape"


##########################################################
# CLASS
##########################################################


class Guide(guide.ComponentGuide):
    """Component Guide Class"""

    compType = TYPE
    compName = NAME
    description = DESCRIPTION

    author = AUTHOR
    url = URL
    email = EMAIL
    version = VERSION

    # Default guide layout, in the guide root local space. The proportions
    # are the ones of the reference rig, scaled down to the size of a
    # standard shifter guide.
    LOC_DEFAULTS = {
        "shoulder": [1.119, 0.0, 0.0],
        "elbow": [3.369, 0.0, -0.878],
        "wrist": [5.819, 0.0, 0.0],
        "hand": [8.182, 0.0, -0.44],
        "aimA": [0.756, 0.0, -0.932],
        "aimB": [3.369, 0.0, -1.878],
        "aimC": [6.154, 0.0, -0.942],
        "aimD": [9.088, 0.0, -0.863],
    }

    LOC_ORDER = CHAIN_LOCS + AIM_LOCS

    # feather counts and bones per feather of a brand new component, also
    # what the creation dialog opens on
    COUNT_DEFAULTS = (5, 5, 5)
    SEGMENT_DEFAULTS = (3, 3, 3)

    def postInit(self):
        """Initialize the position for the guide"""
        self.save_transform = ["root"] + list(self.LOC_ORDER)

        # one variable length list of locators per section
        for section in FEATHER_SECTIONS:
            self.save_transform.append(section.pattern)
            self.addMinMax(section.pattern, 0, -1)

    def addObjects(self):
        """Add the Guide Root and locators"""

        self.root = self.addRoot()

        for name in self.LOC_ORDER:
            if name not in self.tra.keys():
                self.tra[name] = transform.setMatrixPosition(
                    self.root.getMatrix(worldSpace=True),
                    transform.getOffsetPosition(
                        self.root, self.LOC_DEFAULTS[name]))
            setattr(self, name, self.addLoc(name, self.root))

        # the chain, drawn as one line
        self.dispcrv = self.addDispCurve(
            "crv", [self.root, self.shoulder, self.elbow, self.wrist,
                    self.hand])

        # the feather axis of every station, so the fan is readable while
        # placing the guide
        for station, loc in (("A", self.shoulder), ("B", self.elbow),
                             ("C", self.wrist), ("D", self.hand)):
            self.addDispCurve("aim%sCrv" % station,
                              [loc, getattr(self, "aim" + station)])

        self._add_feather_locs()

    def _add_feather_locs(self):
        """One locator per feather, from the count settings.

        A guide that was saved with feather locators brings their transforms
        back in `self.tra`, so hand placed feathers survive a redraw, a
        duplicate and a template. A guide saved before this existed simply
        has none, and the whole set is laid out from the stations and the aim
        locators, which reproduces the layout that used to be computed at
        build time.
        """
        layout = _layout_from_matrices(self.tra)
        self.feather_loc = {}

        for section in FEATHER_SECTIONS:
            count = int(self.values.get(section.count_param, 5))

            # locators saved in the guide win over the setting: never drop a
            # feather the user placed because an attribute got out of sync
            saved = 0
            while section.loc_name(saved) in self.tra.keys():
                saved += 1
            count = max(count, saved)

            if self.root.hasAttr(section.count_param):
                if self.root.attr(section.count_param).get() != count:
                    self.root.attr(section.count_param).set(count)

            for i in range(count):
                name = section.loc_name(i)
                default = _default_feather_matrix(layout, section, i, count)
                if name not in self.tra.keys():
                    self.tra[name] = default

                loc = self.addLoc(name, self.root,
                                  color=FEATHER_LOC_COLOR,
                                  width=FEATHER_LOC_WIDTH)
                _add_feather_axis(
                    loc, _feather_length_at(layout, section, loc),
                    int(self.values.get(section.segment_param, 1)))
                self.connect_x_ray(loc)

                # a redraw loses the mark with the node, put it back on the
                # locators that are still on the default layout
                mark_auto_placed(loc, default)

                self.feather_loc[name] = loc

    def modalPositions(self):
        """Ask the feather counts when the component is drawn.

        Shifter calls this before drawing a component from the UI. The base
        implementation opens the chain initializer as soon as a '#' name is
        in `save_transform`, which is not what this component needs: the
        feather locators are laid out from the chain, only their number is
        missing.
        """
        answer = _ask_feather_counts(self.COUNT_DEFAULTS,
                                     self.SEGMENT_DEFAULTS)
        if answer is None:
            return False

        counts, segments = answer
        for section, count, seg in zip(FEATHER_SECTIONS, counts, segments):
            self.setParamDefValue(section.count_param, int(count))
            self.setParamDefValue(section.segment_param, max(int(seg), 1))

        return True

    def addParameters(self):
        """Add the configurations settings"""

        # feathers -----------------------------------------
        self.pScapula = self.addParam(
            "scapulaFeathers", "long", self.COUNT_DEFAULTS[0], 0, 100)
        self.pSecondary = self.addParam(
            "secondaryFeathers", "long", self.COUNT_DEFAULTS[1], 0, 100)
        self.pPrimary = self.addParam(
            "primaryFeathers", "long", self.COUNT_DEFAULTS[2], 0, 100)

        # bones inside one feather. 1 is the old behaviour, one joint per
        # feather; more makes the feather a chain that the bend, sweep and
        # twist channels of the aim controls can curl.
        self.pScapulaSeg = self.addParam(
            "scapulaSegments", "long", self.SEGMENT_DEFAULTS[0], 1, 20)
        self.pSecondarySeg = self.addParam(
            "secondarySegments", "long", self.SEGMENT_DEFAULTS[1], 1, 20)
        self.pPrimarySeg = self.addParam(
            "primarySegments", "long", self.SEGMENT_DEFAULTS[2], 1, 20)

        self.pSegmentCtls = self.addParam("segmentCtls", "bool", True)

        self.pFeatherFollow = self.addParam(
            "featherFollow", "double", 1.0, 0.0, 1.0)
        self.pFeatherCtlSize = self.addParam(
            "featherCtlSize", "double", 1.0, 0.01, 100.0)
        self.pAutoOrient = self.addParam("autoOrient", "double", 1.0, 0.0, 1.0)

        # chain --------------------------------------------
        self.pBlend = self.addParam("blend", "double", 1.0, 0.0, 1.0)
        self.pMaxStretch = self.addParam(
            "maxstretch", "double", 1.5, 1.0, 99.0)

        self.pCtlSize = self.addParam("ctlSize", "double", 1.0, 0.01, 100.0)

        self.pUseIndex = self.addParam("useIndex", "bool", False)
        self.pParentJointIndex = self.addParam(
            "parentJointIndex", "long", -1, None, None)


##########################################################
# GUIDE HELPERS
#
# Everything below works on a guide that is already in the scene, so the
# settings window and the tests can add, remove and re-spread the feather
# locators without going through a redraw of the component.
##########################################################


def _matrix_pos(m):
    """Position of a matrix, as a vector."""
    return datatypes.Vector(m[3][0], m[3][1], m[3][2])


def _matrix_axis(m, i):
    """One axis of a matrix, normalized."""
    v = datatypes.Vector(m[i][0], m[i][1], m[i][2])
    if v.length() < 1e-6:
        return datatypes.Vector(0, 1, 0)
    return v.normal()


def _nlerp(v0, v1, t):
    """Normalized linear interpolation of two directions."""
    v = v0 * (1.0 - t) + v1 * t
    if v.length() < 1e-5:
        return datatypes.Vector(v0)
    return v.normal()


# negates the local X axis of a matrix, which is what turns a frame into the
# left handed one a mirrored guide is made of
FLIP_X = datatypes.Matrix([[-1.0, 0.0, 0.0, 0.0],
                           [0.0, 1.0, 0.0, 0.0],
                           [0.0, 0.0, 1.0, 0.0],
                           [0.0, 0.0, 0.0, 1.0]])


def _is_mirrored(m):
    """True when a matrix is left handed, as a mirrored guide is."""
    x = _matrix_axis(m, 0)
    y = _matrix_axis(m, 1)
    z = _matrix_axis(m, 2)
    return ((x ^ y) * z) < 0.0


def _layout_from_matrices(matrices):
    """The numbers the feather layout is built from.

    Args:
        matrices (dict): guide locator name -> world matrix.

    Returns:
        dict: positions, feather direction and feather length of every
            station, and the normal of the wing plane.
    """
    pos = {}
    for name in CHAIN_LOCS + AIM_LOCS:
        if name in matrices:
            pos[name] = _matrix_pos(matrices[name])

    layout = {"pos": pos, "dir": {}, "len": {},
              "normal": datatypes.Vector(0, 1, 0),
              "mirrored": False}

    # A guide mirrored by Duplicate Symmetry carries left handed matrices.
    # New feather locators are built the same way, so the whole guide reads
    # the same and an untouched locator can still be told from a hand placed
    # one.
    if "shoulder" in matrices:
        layout["mirrored"] = _is_mirrored(matrices["shoulder"])

    if not all(name in pos for name in CHAIN_LOCS):
        # a half drawn guide, nothing to lay out from
        return layout

    normal = vector.getPlaneNormal(pos["shoulder"], pos["elbow"], pos["wrist"])
    if normal.length() > 1e-5:
        layout["normal"] = normal.normal()

    for station in CHAIN_LOCS:
        aim = FeatherSection.AIM_OF[station]
        if aim not in pos:
            continue
        v = pos[aim] - pos[station]
        if v.length() < 1e-5:
            v = layout["normal"] ^ (pos["wrist"] - pos["shoulder"])
        layout["len"][station] = max(v.length(), 1e-4)
        layout["dir"][station] = v.normal()

    return layout


def _feather_t(i, count):
    """Where feather `i` of `count` sits along its section."""
    return float(i + 1) / (count + 1.0)


def _default_feather_length(layout, section, i, count):
    t = _feather_t(i, count)
    near = layout["len"].get(section.near, 1.0)
    far = layout["len"].get(section.far, 1.0)
    return (1.0 - t) * near + t * far


def _feather_length_at(layout, section, loc):
    """Length of a feather that already sits somewhere in the guide.

    Same numbers the build uses: the aim lengths interpolated on where the
    locator projects along its section, scaled by the locator itself.
    """
    if section.near not in layout["pos"] or section.far not in layout["pos"]:
        return 1.0

    p_near = layout["pos"][section.near]
    p_far = layout["pos"][section.far]
    seg = p_far - p_near

    m = loc.getMatrix(worldSpace=True)
    pos = _matrix_pos(m)
    t = min(max(((pos - p_near) * seg) / max(seg * seg, 1e-8), 0.0), 1.0)

    near = layout["len"].get(section.near, 1.0)
    far = layout["len"].get(section.far, 1.0)

    return ((1.0 - t) * near + t * far) * _loc_scale(loc)


def _loc_scale(loc):
    """Scale a locator carries on its own +Y, its parent left out."""
    return _matrix_scale(_to_local(loc), 1)


def _matrix_scale(m, i):
    """Length of one axis of a matrix: the scale on that axis."""
    v = datatypes.Vector(m[i][0], m[i][1], m[i][2])
    return max(v.length(), 1e-4)


def _default_feather_matrix(layout, section, i, count):
    """Rest transform of a feather that has not been placed by hand.

    The feather sits on the line between the two stations of its section,
    and points at the direction interpolated between the two aim locators,
    which is the fan the reference rig ends up with.
    """
    t = _feather_t(i, count)

    if section.near not in layout["pos"] or section.far not in layout["pos"]:
        return transform.getTransformFromPos(datatypes.Vector(0, 0, 0))

    pos = vector.linearlyInterpolate(
        layout["pos"][section.near], layout["pos"][section.far], t)

    normal = layout["normal"]
    f_dir = _nlerp(layout["dir"].get(section.near, normal),
                   layout["dir"].get(section.far, normal), t)

    m = transform.getRotationFromAxis(f_dir, normal, "yx", False)
    if layout.get("mirrored"):
        m = FLIP_X * m

    return transform.setMatrixPosition(m, pos)


def _add_feather_axis(loc, length, segments=1):
    """Draw the feather direction into the locator itself.

    A line along the local +Y with a barb on the +X side: the line is the
    direction the feather points at, the barb the roll around it. With more
    than one bone in a feather the line is ticked where the bones meet. The
    curve is merged into the locator as an extra shape, the same way
    `add_ref_axis` does it, so the guide keeps one node per feather.

    Called again on a locator that already has one, the old line is thrown
    away first: its length and its ticks are baked in its points, so a
    re-spread or a new bone count has to redraw it.
    """
    length = max(float(length), 1e-3)
    segments = max(int(segments), 1)
    tick = length * 0.05

    points = [(0.0, 0.0, 0.0)]
    for k in range(1, segments):
        y = length * k / float(segments)
        points.extend([(0.0, y, 0.0), (tick, y, 0.0), (-tick, y, 0.0),
                       (0.0, y, 0.0)])

    points += [(0.0, length, 0.0),
               (length * 0.12, length * 0.82, 0.0)]

    old = [shp for shp in loc.getShapes()
           if AXIS_SHAPE_SUFFIX in shp.nodeName()]
    if old:
        pm.delete(old)

    crv = pm.curve(degree=1, point=points, knot=list(range(len(points))))
    pm.parent(crv, loc, relative=True)

    for shp in crv.getShapes():
        shp.isHistoricallyInteresting.set(False)
        shp.attr("overrideEnabled").set(True)
        shp.attr("overrideColor").set(FEATHER_LOC_COLOR)
        pm.rename(shp, loc.nodeName() + AXIS_SHAPE_SUFFIX)
        loc.addChild(shp, add=True, shape=True)

    pm.delete(crv)


def _guide_locators(root):
    """The locators of a guide root, by their local name."""
    prefix = root.nodeName()
    if prefix.endswith("_root"):
        prefix = prefix[:-len("root")]
    else:
        prefix = prefix + "_"

    found = {}
    for n in root.listRelatives(allDescendents=True, type="transform"):
        name = n.nodeName()
        if name.startswith(prefix):
            found[name[len(prefix):]] = n
    return found, prefix


def _matrix_close(a, b, tolerance=EDITED_TOLERANCE):
    for row in range(4):
        for col in range(4):
            if abs(a[row][col] - b[row][col]) > tolerance:
                return False
    return True


def _matrix_to_string(m):
    return ",".join("%.6f" % m[row][col]
                    for row in range(4) for col in range(4))


def _matrix_from_string(text):
    values = [float(v) for v in text.split(",")]
    return datatypes.Matrix([values[0:4], values[4:8],
                             values[8:12], values[12:16]])


def _to_local(loc, m_world=None):
    """A world matrix, in the space of the parent of a locator.

    Everything about "has this been moved" is compared in the space of the
    guide root: moving the whole guide, or the model above it, must not turn
    every feather into a hand placed one. `drawFromUI` alone resets the root
    position right after the component is drawn.
    """
    if m_world is None:
        m_world = loc.getMatrix(worldSpace=True)

    parent = loc.getParent()
    if parent is None:
        return m_world

    return m_world * parent.getMatrix(worldSpace=True).inverse()


def mark_auto_placed(loc, default_m=None):
    """Remember that a locator is exactly where the component put it.

    The mark is what tells a locator the user has moved from one that is
    still on the default layout, and it survives the stations being moved
    afterwards: a plain comparison against the current default would call
    every locator "hand placed" as soon as the elbow is dragged.

    With `default_m` given the mark is only written when the locator really
    sits on it, which is how a redrawn guide gets its marks back.
    """
    if default_m is not None and not _matrix_close(_to_local(loc),
                                                   _to_local(loc, default_m)):
        return False

    if not loc.hasAttr(AUTO_PLACED_ATTR):
        pm.addAttr(loc, longName=AUTO_PLACED_ATTR, dataType="string")
    loc.attr(AUTO_PLACED_ATTR).set(_matrix_to_string(_to_local(loc)))
    return True


def _is_auto_placed(loc, default_m):
    """True when a locator has not been moved since it was laid out."""
    local = _to_local(loc)

    if loc.hasAttr(AUTO_PLACED_ATTR):
        stamp = loc.attr(AUTO_PLACED_ATTR).get()
        if stamp:
            try:
                return _matrix_close(local, _matrix_from_string(stamp))
            except ValueError:
                pass

    # no mark: a guide drawn from a template or an older version, fall back
    # on the layout it would get right now
    return _matrix_close(local, _to_local(loc, default_m))


def sync_feather_locators(root, reset=False, verbose=False):
    """Match the feather locators of a guide to its feather counts.

    Called when a count changes in the settings window, and by the
    *Distribute* button.

    Locators that are still where the component put them are re-spread, so
    going from 5 to 6 feathers gives an even 6, while any locator that was
    moved, rotated or scaled by hand is left exactly where it is. `reset`
    forces the whole set back to the default layout.

    Args:
        root (dagNode): the guide root of a simple_wing_01 component.
        reset (bool): re-spread every locator, hand placed ones included.
        verbose (bool): print what was added and removed.

    Returns:
        tuple: (created, deleted) locator names.
    """
    found, prefix = _guide_locators(root)

    matrices = {name: node.getMatrix(worldSpace=True)
                for name, node in found.items()}
    layout = _layout_from_matrices(matrices)

    created, deleted = [], []

    for section in FEATHER_SECTIONS:
        count = int(root.attr(section.count_param).get())
        segments = 1
        if root.hasAttr(section.segment_param):
            segments = max(int(root.attr(section.segment_param).get()), 1)

        existing = []
        i = 0
        while section.loc_name(i) in found:
            existing.append(found[section.loc_name(i)])
            i += 1
        old_count = len(existing)

        # ------------------------------------------------ remove the extra
        for node in existing[count:]:
            deleted.append(node.nodeName())
            pm.delete(node)
        existing = existing[:count]

        # ------------------------------------ re-spread the untouched ones
        for i, node in enumerate(existing):
            if reset or _is_auto_placed(
                    node, _default_feather_matrix(layout, section, i,
                                                  old_count)):
                node.setMatrix(
                    _default_feather_matrix(layout, section, i, count),
                    worldSpace=True)
                mark_auto_placed(node)

            # The drawn axis bakes its length and its bone ticks in the
            # curve, so it is redrawn either way. Redrawing replaces the
            # shape, so the x ray connection has to be made again.
            _add_feather_axis(node, _feather_length_at(layout, section, node),
                              segments)
            _connect_x_ray(root, node)

        # ------------------------------------------------ add the missing
        for i in range(len(existing), count):
            name = section.loc_name(i)
            loc = icon.guideLocatorIcon(
                root,
                prefix + name,
                color=FEATHER_LOC_COLOR,
                m=_default_feather_matrix(layout, section, i, count),
                width=FEATHER_LOC_WIDTH)
            _add_feather_axis(
                loc, _feather_length_at(layout, section, loc), segments)
            _connect_x_ray(root, loc)
            mark_auto_placed(loc)
            created.append(loc.nodeName())

    if verbose:
        pm.displayInfo("simple_wing_01: %s feather locators added, %s removed"
                       % (len(created), len(deleted)))

    return created, deleted


def _connect_x_ray(root, loc):
    """Hook a new locator on the guide x ray attribute, if there is one."""
    model = root.getParent(generations=-1)
    if model is None or not model.hasAttr("guide_x_ray"):
        return
    for shp in loc.getShapes():
        if not shp.hasAttr("alwaysDrawOnTop"):
            continue
        if not shp.attr("alwaysDrawOnTop").listConnections():
            pm.connectAttr(model.attr("guide_x_ray"),
                           shp.attr("alwaysDrawOnTop"))


##########################################################
# CREATION DIALOG
##########################################################

class FeatherCountDialog(QtWidgets.QDialog):
    """The little window that asks the feather layout on creation."""

    def __init__(self, counts, segments, parent=None):
        super(FeatherCountDialog, self).__init__(parent)

        self.setWindowTitle("simple_wing_01")
        self.setWindowFlags(QtCore.Qt.Window)

        layout = QtWidgets.QVBoxLayout(self)

        label = QtWidgets.QLabel(
            "How many feathers on each section, and how many bones in one "
            "feather?\n\n"
            "One guide locator is drawn per feather, so its position and "
            "its direction can be adjusted. A feather with more than one "
            "bone is a chain that the bend, sweep and twist channels of the "
            "aim controls curl. Both can still be changed later in the "
            "component settings.")
        label.setWordWrap(True)
        layout.addWidget(label)

        grid = QtWidgets.QGridLayout()
        grid.addWidget(QtWidgets.QLabel("<b>Feathers</b>"), 0, 1)
        grid.addWidget(QtWidgets.QLabel("<b>Bones each</b>"), 0, 2)

        self.count_spin = []
        self.segment_spin = []
        rows = ("Scapula (shoulder - elbow)",
                "Secondary (elbow - wrist)",
                "Primary (wrist - hand)")

        for row, text in enumerate(rows):
            grid.addWidget(QtWidgets.QLabel(text), row + 1, 0)

            count = QtWidgets.QSpinBox()
            count.setMinimum(0)
            count.setMaximum(100)
            count.setValue(int(counts[row]))
            grid.addWidget(count, row + 1, 1)
            self.count_spin.append(count)

            seg = QtWidgets.QSpinBox()
            seg.setMinimum(1)
            seg.setMaximum(20)
            seg.setValue(int(segments[row]))
            grid.addWidget(seg, row + 1, 2)
            self.segment_spin.append(seg)

        layout.addLayout(grid)

        buttons = QtWidgets.QDialogButtonBox(
            QtWidgets.QDialogButtonBox.Ok | QtWidgets.QDialogButtonBox.Cancel)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def counts(self):
        return [box.value() for box in self.count_spin]

    def segments(self):
        return [box.value() for box in self.segment_spin]


def _ask_feather_counts(counts, segments):
    """Feather counts and bones from the user, or the defaults with no UI.

    Returns None when the dialog is cancelled, which aborts the draw.
    """
    if pm.about(batch=True) or QtWidgets.QApplication.instance() is None:
        return list(counts), list(segments)

    try:
        parent = pyqt.maya_main_window()
    except Exception:
        parent = None

    dialog = FeatherCountDialog(counts, segments, parent)
    if not dialog.exec_():
        return None

    return dialog.counts(), dialog.segments()


##########################################################
# Setting Page
##########################################################

class settingsTab(QtWidgets.QDialog, sui.Ui_Form):
    """The Component settings UI"""

    def __init__(self, parent=None):
        super(settingsTab, self).__init__(parent)
        self.setupUi(self)


class componentSettings(MayaQWidgetDockableMixin, guide.componentMainSettings):
    """Create the component setting window"""

    def __init__(self, parent=None):
        self.toolName = TYPE
        # Delete old instances of the componet settings window.
        pyqt.deleteInstances(self, MayaQDockWidget)

        super(componentSettings, self).__init__(parent=parent)
        self.settingsTab = settingsTab()

        self.setup_componentSettingWindow()
        self.create_componentControls()
        self.populate_componentControls()
        self.create_componentLayout()
        self.create_componentConnections()

    def setup_componentSettingWindow(self):
        self.mayaMainWindow = pyqt.maya_main_window()

        self.setObjectName(self.toolName)
        self.setWindowFlags(QtCore.Qt.Window)
        self.setWindowTitle(TYPE)
        self.resize(400, 620)

    def create_componentControls(self):
        return

    def populate_componentControls(self):
        """Populate the controls values from the guide root attributes."""

        self.tabs.insertTab(1, self.settingsTab, "Component Settings")

        tab = self.settingsTab

        tab.scapulaFeathers_spinBox.setValue(
            self.root.attr("scapulaFeathers").get())
        tab.secondaryFeathers_spinBox.setValue(
            self.root.attr("secondaryFeathers").get())
        tab.primaryFeathers_spinBox.setValue(
            self.root.attr("primaryFeathers").get())

        # a guide drawn before the bone chains existed has none of these:
        # show the widgets greyed out rather than failing to open, the
        # attributes come back with Update Guide
        for widget, attr in ((tab.scapulaSegments_spinBox,
                              "scapulaSegments"),
                             (tab.secondarySegments_spinBox,
                              "secondarySegments"),
                             (tab.primarySegments_spinBox, "primarySegments"),
                             (tab.segmentCtls_checkBox, "segmentCtls")):
            if not self.root.hasAttr(attr):
                widget.setEnabled(False)
                widget.setToolTip(
                    "This guide was drawn before the feather chains existed. "
                    "Press Update Guide to get the setting.")
                continue

            value = self.root.attr(attr).get()
            if hasattr(widget, "setChecked"):
                widget.setChecked(value)
            else:
                widget.setValue(value)

        tab.featherFollow_spinBox.setValue(
            self.root.attr("featherFollow").get())
        tab.featherCtlSize_spinBox.setValue(
            self.root.attr("featherCtlSize").get())
        tab.autoOrient_spinBox.setValue(self.root.attr("autoOrient").get())

        tab.blend_spinBox.setValue(self.root.attr("blend").get())
        tab.maxstretch_spinBox.setValue(self.root.attr("maxstretch").get())
        tab.ctlSize_spinBox.setValue(self.root.attr("ctlSize").get())

    def create_componentLayout(self):

        self.settings_layout = QtWidgets.QVBoxLayout()
        self.settings_layout.addWidget(self.tabs)
        self.settings_layout.addWidget(self.close_button)

        self.setLayout(self.settings_layout)

    def create_componentConnections(self):

        tab = self.settingsTab

        # a feather count also adds or removes guide locators
        for widget, attr in [
            (tab.scapulaFeathers_spinBox, "scapulaFeathers"),
            (tab.secondaryFeathers_spinBox, "secondaryFeathers"),
            (tab.primaryFeathers_spinBox, "primaryFeathers"),
        ]:
            widget.valueChanged.connect(
                partial(self.updateFeatherCount, widget, attr))

        # a bone count only changes what the locator draws
        for widget, attr in [
            (tab.scapulaSegments_spinBox, "scapulaSegments"),
            (tab.secondarySegments_spinBox, "secondarySegments"),
            (tab.primarySegments_spinBox, "primarySegments"),
        ]:
            widget.valueChanged.connect(
                partial(self.updateFeatherSegments, widget, attr))

        tab.segmentCtls_checkBox.stateChanged.connect(
            partial(self.updateCheck, tab.segmentCtls_checkBox, "segmentCtls"))

        for widget, attr in [
            (tab.featherFollow_spinBox, "featherFollow"),
            (tab.featherCtlSize_spinBox, "featherCtlSize"),
            (tab.autoOrient_spinBox, "autoOrient"),
            (tab.blend_spinBox, "blend"),
            (tab.maxstretch_spinBox, "maxstretch"),
            (tab.ctlSize_spinBox, "ctlSize"),
        ]:
            widget.valueChanged.connect(
                partial(self.updateSpinBox, widget, attr))

        tab.distribute_pushButton.clicked.connect(self.distributeFeathers)
        tab.select_pushButton.clicked.connect(self.selectFeatherLocators)

    # -----------------------------------------------------
    def updateFeatherCount(self, sourceWidget, targetAttr, *args):
        """Write the count, then match the locators to it."""
        self.updateSpinBox(sourceWidget, targetAttr)
        sync_feather_locators(self.root)
        return True

    def updateFeatherSegments(self, sourceWidget, targetAttr, *args):
        """Write the bone count, then redraw the ticks on the locators."""
        self.updateSpinBox(sourceWidget, targetAttr)
        sync_feather_locators(self.root)
        return True

    def distributeFeathers(self):
        """Put every feather locator back on the default layout."""
        sync_feather_locators(self.root, reset=True)
        pm.displayInfo(
            "simple_wing_01: feather locators spread along the sections")

    def selectFeatherLocators(self):
        """Select all the feather locators, ready to be moved."""
        found, _ = _guide_locators(self.root)
        locs = []
        for section in FEATHER_SECTIONS:
            i = 0
            while section.loc_name(i) in found:
                locs.append(found[section.loc_name(i)])
                i += 1
        if locs:
            pm.select(locs)
        else:
            pm.displayWarning("simple_wing_01: no feather locator to select")

    def dockCloseEventTriggered(self):
        pyqt.deleteInstances(self, MayaQDockWidget)
