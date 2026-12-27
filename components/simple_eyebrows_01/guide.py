"""Guide Simple Eyebrows 01 module"""

from functools import partial

import pymel.core as pm
from pymel.core import datatypes

from mgear.shifter.component import guide
from mgear.core import transform, pyqt
from mgear.vendor.Qt import QtWidgets, QtCore

from maya.app.general.mayaMixin import MayaQWidgetDockableMixin
from maya.app.general.mayaMixin import MayaQDockWidget

from . import settingsUI as sui


# guide info
AUTHOR = "Based on the 'eyebrows' setup"
URL = ""
EMAIL = ""
VERSION = [1, 0, 0]
TYPE = "simple_eyebrows_01"
NAME = "eyebrows"
DESCRIPTION = (
    "Simple eyebrows rig, both brows in one module.\n\n"
    "Each brow gets a master control that carries the whole brow, three "
    "main controls, inner / mid / outer, and two shift controls blended "
    "between them. A joint between the two inner points rides their "
    "midpoint.\n\n"
    "The guide locators do the job the tuner nodes do in the source rig: "
    "they place every control and joint. The push the tuners carried is "
    "the control's own translate Z.\n\n"
    "Only one brow has to be placed by hand, the component settings can "
    "copy it across to the other side."
)


# side locators, as (left, right)
MIRROR_PAIRS = (("innerL", "innerR"),
                ("midL", "midR"),
                ("outerL", "outerR"),
                ("shiftInL", "shiftInR"),
                ("shiftOutL", "shiftOutR"))

# reflection across the YZ plane of the guide root
MIRROR_X = datatypes.Matrix([-1.0, 0.0, 0.0, 0.0],
                            [0.0, 1.0, 0.0, 0.0],
                            [0.0, 0.0, 1.0, 0.0],
                            [0.0, 0.0, 0.0, 1.0])


def find_locator(root, name):
    """Return the guide locator `name` under the guide root, or None."""
    suffix = "_" + name
    for child in root.getChildren(type="transform"):
        if child.nodeName().split(":")[-1].endswith(suffix):
            return child
    return None


def mirror_locators(root, source_side):
    """Copy the locators of one brow onto the other, mirrored.

    Position and orientation are mirrored across the YZ plane of the guide
    root. The rotation is conjugated rather than plain reflected, so the
    copied locator keeps a right handed frame and the same axis convention
    as its source. That is what the component expects from a right side
    point, see the mirrorConf it builds for the controls.

    Args:
        root (dagNode): the guide root.
        source_side (str): "L" or "R", the side to copy from.

    Returns:
        tuple: the names written, and the names that could not be resolved.
    """
    root_m = root.getMatrix(worldSpace=True)
    root_inv = root_m.inverse()

    done = []
    missing = []

    for left, right in MIRROR_PAIRS:
        if source_side == "L":
            src_name, dst_name = left, right
        else:
            src_name, dst_name = right, left

        src = find_locator(root, src_name)
        dst = find_locator(root, dst_name)
        if src is None or dst is None:
            missing.append(src_name if src is None else dst_name)
            continue

        local = src.getMatrix(worldSpace=True) * root_inv
        dst.setMatrix(MIRROR_X * local * MIRROR_X * root_m, worldSpace=True)
        done.append(dst_name)

    return done, missing


def ref_axis_width(loc, width=0.5):
    """Width to ask add_ref_axis for, so the axis is not drawn squared.

    mGear's add_ref_axis freezes the locator world scale into the points of
    the axis curve and then parents that shape back under the same locator,
    so the drawn axis picks up the world scale a second time. Dividing the
    requested width by the scale once cancels the extra factor.
    """
    m = loc.getMatrix(worldSpace=True)
    scale = (m[0][0] ** 2 + m[0][1] ** 2 + m[0][2] ** 2) ** 0.5
    return width / max(scale, 1e-6)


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

    joint_names_description = [
        "innerL", "midL", "outerL", "shiftInL", "shiftOutL",
        "innerR", "midR", "outerR", "shiftInR", "shiftOutR",
        "center",
    ]

    # default guide layout, in the guide root local space. Each brow is a
    # straight, evenly spaced row along the root X axis, so the locators are
    # easy to read and to drag onto the model one by one. The arch is what
    # the rigger builds by moving them; the component does not need one, it
    # takes its frame from the guide root, not from the locator spread.
    LOC_DEFAULTS = {
        "innerL": [0.3, 0.0, 0.0],
        "shiftInL": [0.45, 0.0, 0.0],
        "midL": [0.6, 0.0, 0.0],
        "shiftOutL": [0.75, 0.0, 0.0],
        "outerL": [0.9, 0.0, 0.0],
        "innerR": [-0.3, 0.0, 0.0],
        "shiftInR": [-0.45, 0.0, 0.0],
        "midR": [-0.6, 0.0, 0.0],
        "shiftOutR": [-0.75, 0.0, 0.0],
        "outerR": [-0.9, 0.0, 0.0],
    }

    # locator icon size, half of mGear's 0.5 default
    LOC_WIDTH = 0.25

    # each brow, inner to outer
    BROW_L = ["innerL", "shiftInL", "midL", "shiftOutL", "outerL"]
    BROW_R = ["innerR", "shiftInR", "midR", "shiftOutR", "outerR"]

    def postInit(self):
        """Initialize the position for the guide"""
        self.save_transform = ["root"] + self.BROW_L + self.BROW_R

    def addObjects(self):
        """Add the Guide Root and locators"""

        self.root = self.addRoot()
        self.add_ref_axis(self.root, width=ref_axis_width(self.root))

        for name in self.BROW_L + self.BROW_R:
            pos = transform.getOffsetPosition(
                self.root, self.LOC_DEFAULTS[name])
            setattr(self, name,
                    self.addLoc(name, self.root, pos, width=self.LOC_WIDTH))

    def addParameters(self):
        """Add the configurations settings"""

        # behaviour ---------------------------------------
        self.pShiftBias = self.addParam("shiftBias", "double", 0.5, 0.0, 1.0)
        self.pMidSlide = self.addParam("midSlide", "bool", True)
        self.pMidSlideY = self.addParam("midSlideY", "double", 1.0, 0.0, 1.0)
        self.pCtlSize = self.addParam("ctlSize", "double", 1.0, 0.01, 100.0)
        self.pUseLocatorOri = self.addParam(
            "useLocatorOrientation", "bool", True)

        self.pUseIndex = self.addParam("useIndex", "bool", False)
        self.pParentJointIndex = self.addParam(
            "parentJointIndex", "long", -1, None, None)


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
        self.resize(400, 520)

    def create_componentControls(self):
        return

    def populate_componentControls(self):
        """Populate the controls values from the guide root attributes."""

        self.tabs.insertTab(1, self.settingsTab, "Component Settings")

        tab = self.settingsTab

        tab.shiftBias_spinBox.setValue(self.root.attr("shiftBias").get())
        tab.ctlSize_spinBox.setValue(self.root.attr("ctlSize").get())
        tab.midSlide_checkBox.setChecked(self.root.attr("midSlide").get())
        tab.midSlideY_spinBox.setValue(self.root.attr("midSlideY").get())
        tab.useLocatorOrientation_checkBox.setChecked(
            self.root.attr("useLocatorOrientation").get())

    def create_componentLayout(self):

        self.settings_layout = QtWidgets.QVBoxLayout()
        self.settings_layout.addWidget(self.tabs)
        self.settings_layout.addWidget(self.close_button)

        self.setLayout(self.settings_layout)

    def create_componentConnections(self):

        tab = self.settingsTab

        for widget, attr in [
            (tab.shiftBias_spinBox, "shiftBias"),
            (tab.midSlideY_spinBox, "midSlideY"),
            (tab.ctlSize_spinBox, "ctlSize"),
        ]:
            widget.valueChanged.connect(
                partial(self.updateSpinBox, widget, attr))

        for widget, attr in [
            (tab.midSlide_checkBox, "midSlide"),
            (tab.useLocatorOrientation_checkBox, "useLocatorOrientation"),
        ]:
            widget.stateChanged.connect(
                partial(self.updateCheck, widget, attr))

        tab.mirrorLtoR_pushButton.clicked.connect(
            partial(self.mirror_guide, "L"))
        tab.mirrorRtoL_pushButton.clicked.connect(
            partial(self.mirror_guide, "R"))

    def mirror_guide(self, source_side, *args):
        """Mirror one brow onto the other, from the settings UI."""

        done, missing = mirror_locators(self.root, source_side)

        if missing:
            pm.displayWarning(
                "Locators not found on the guide, skipped: %s"
                % ", ".join(missing))
        if done:
            pm.displayInfo(
                "Mirrored %s -> %s: %s"
                % (source_side,
                   "R" if source_side == "L" else "L",
                   ", ".join(done)))

    def dockCloseEventTriggered(self):
        pyqt.deleteInstances(self, MayaQDockWidget)
