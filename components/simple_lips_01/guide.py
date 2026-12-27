"""Guide Simple Lips 01 module"""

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
AUTHOR = "Based on the 'simple lips' setup"
URL = ""
EMAIL = ""
VERSION = [1, 0, 0]
TYPE = "simple_lips_01"
NAME = "lips"
DESCRIPTION = (
    "Simple lips rig.\n\n"
    "8 points around the mouth. 'upper', 'lower' and the 2 corners get a "
    "main control plus a tweak control, the 4 in between points are blended "
    "between their two neighbours.\n\n"
    "Set 'mouthRef' to a mouth_01 or mouth_02 guide root to make the upper "
    "lips follow its upper lip control, the lower lips its lower lip "
    "control, and the corners a blend of the two driven by the "
    "'cornerFollow' channel.\n\n"
    "Only one side of the rim has to be placed by hand: the component "
    "settings can copy it across to the other side."
)

# side locators, as (left, right). The center ones, 'upper' and 'lower', sit
# on the mirror plane and are never touched by the symmetry buttons.
MIRROR_PAIRS = (("upperL", "upperR"),
                ("cornerL", "cornerR"),
                ("lowerL", "lowerR"))

# reflection across the YZ plane of the guide root
MIRROR_X = datatypes.Matrix([-1.0, 0.0, 0.0, 0.0],
                            [0.0, 1.0, 0.0, 0.0],
                            [0.0, 0.0, 1.0, 0.0],
                            [0.0, 0.0, 0.0, 1.0])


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


def find_locator(root, name):
    """Return the guide locator `name` under the guide root, or None."""
    suffix = "_" + name
    for child in root.getChildren(type="transform"):
        if child.nodeName().split(":")[-1].endswith(suffix):
            return child
    return None


def mirror_locators(root, source_side):
    """Copy the locators of one side of the rim onto the other, mirrored.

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
        "upper", "lower", "cornerL", "cornerR",
        "upperL", "upperR", "lowerL", "lowerR",
    ]

    # default guide layout, in the guide root local space
    LOC_DEFAULTS = {
        "upper": [0.0, 0.62, 0.0],
        "lower": [0.0, -0.605, 0.0],
        "cornerL": [1.524, 0.0, 0.0],
        "cornerR": [-1.524, 0.0, 0.0],
        "upperL": [0.786, 0.453, 0.0],
        "upperR": [-0.786, 0.453, 0.0],
        "lowerL": [0.788, -0.443, 0.0],
        "lowerR": [-0.788, -0.443, 0.0],
    }

    # the mouth rim, in order
    RIM = ["upper", "upperL", "cornerL", "lowerL",
           "lower", "lowerR", "cornerR", "upperR"]

    def postInit(self):
        """Initialize the position for the guide"""
        self.save_transform = ["root"] + list(self.RIM)

    def addObjects(self):
        """Add the Guide Root and locators"""

        self.root = self.addRoot()
        self.add_ref_axis(self.root, width=ref_axis_width(self.root))

        for name in self.RIM:
            pos = transform.getOffsetPosition(
                self.root, self.LOC_DEFAULTS[name])
            setattr(self, name, self.addLoc(name, self.root, pos))

    def addParameters(self):
        """Add the configurations settings"""

        # mouth module reference ---------------------------
        self.pMouthRef = self.addParam("mouthRef", "string", "")

        # behaviour ---------------------------------------
        self.pCornerBias = self.addParam("cornerBias", "double", 0.5, 0.0, 1.0)

        # move control travel, as a ratio of the control move
        self.pMoveSideTravel = self.addParam(
            "moveSideTravel", "double", 1.0, 0.0, 10.0)
        self.pMoveUpTravel = self.addParam(
            "moveUpTravel", "double", 1.0, 0.0, 10.0)
        self.pMoveMaxAngle = self.addParam(
            "moveMaxAngle", "double", 80.0, 0.0, 89.0)
        self.pMoveCornerLag = self.addParam(
            "moveCornerLag", "double", 0.5, 0.0, 1.0)
        self.pMoveArcRadius = self.addParam(
            "moveArcRadius", "double", 0.0, 0.0, 100.0)

        # how far in front of the module center the move control floats
        self.pMoveCtlDistance = self.addParam(
            "moveCtlDistance", "double", 0.6, 0.0, 100.0)

        self.pCtlSize = self.addParam("ctlSize", "double", 1.0, 0.01, 100.0)
        self.pUseLocatorOri = self.addParam(
            "useLocatorOrientation", "bool", True)

        # follow default values ---------------------------
        self.pUpperFollow = self.addParam("upperFollow", "double", 1.0, 0, 1)
        self.pLowerFollow = self.addParam("lowerFollow", "double", 1.0, 0, 1)
        self.pCornerFollow = self.addParam("cornerFollow", "double", 0.5, 0, 1)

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
        self.resize(400, 500)

    def create_componentControls(self):
        return

    def populate_componentControls(self):
        """Populate the controls values from the guide root attributes."""

        self.tabs.insertTab(1, self.settingsTab, "Component Settings")

        tab = self.settingsTab

        tab.mouthRef_lineEdit.setText(self.root.attr("mouthRef").get())

        tab.cornerBias_spinBox.setValue(self.root.attr("cornerBias").get())
        tab.moveSideTravel_spinBox.setValue(
            self.root.attr("moveSideTravel").get())
        tab.moveUpTravel_spinBox.setValue(
            self.root.attr("moveUpTravel").get())
        tab.moveMaxAngle_spinBox.setValue(
            self.root.attr("moveMaxAngle").get())
        tab.moveCornerLag_spinBox.setValue(
            self.root.attr("moveCornerLag").get())
        tab.moveArcRadius_spinBox.setValue(
            self.root.attr("moveArcRadius").get())
        tab.moveCtlDistance_spinBox.setValue(
            self.root.attr("moveCtlDistance").get())
        tab.ctlSize_spinBox.setValue(self.root.attr("ctlSize").get())
        tab.useLocatorOrientation_checkBox.setChecked(
            self.root.attr("useLocatorOrientation").get())

        tab.upperFollow_spinBox.setValue(self.root.attr("upperFollow").get())
        tab.lowerFollow_spinBox.setValue(self.root.attr("lowerFollow").get())
        tab.cornerFollow_spinBox.setValue(self.root.attr("cornerFollow").get())

    def create_componentLayout(self):

        self.settings_layout = QtWidgets.QVBoxLayout()
        self.settings_layout.addWidget(self.tabs)
        self.settings_layout.addWidget(self.close_button)

        self.setLayout(self.settings_layout)

    def create_componentConnections(self):

        tab = self.settingsTab

        tab.mouthRef_pushButton.clicked.connect(
            partial(self.updateHostUI, tab.mouthRef_lineEdit, "mouthRef"))
        tab.mouthRefClear_pushButton.clicked.connect(self.clear_mouth_ref)

        tab.mirrorLtoR_pushButton.clicked.connect(
            partial(self.mirror_guide, "L"))
        tab.mirrorRtoL_pushButton.clicked.connect(
            partial(self.mirror_guide, "R"))

        for widget, attr in [
            (tab.cornerBias_spinBox, "cornerBias"),
            (tab.moveSideTravel_spinBox, "moveSideTravel"),
            (tab.moveUpTravel_spinBox, "moveUpTravel"),
            (tab.moveMaxAngle_spinBox, "moveMaxAngle"),
            (tab.moveCornerLag_spinBox, "moveCornerLag"),
            (tab.moveArcRadius_spinBox, "moveArcRadius"),
            (tab.moveCtlDistance_spinBox, "moveCtlDistance"),
            (tab.ctlSize_spinBox, "ctlSize"),
            (tab.upperFollow_spinBox, "upperFollow"),
            (tab.lowerFollow_spinBox, "lowerFollow"),
            (tab.cornerFollow_spinBox, "cornerFollow"),
        ]:
            widget.valueChanged.connect(
                partial(self.updateSpinBox, widget, attr))

        tab.useLocatorOrientation_checkBox.stateChanged.connect(
            partial(self.updateCheck,
                    tab.useLocatorOrientation_checkBox,
                    "useLocatorOrientation"))

    def mirror_guide(self, source_side, *args):
        """Mirror one side of the rim onto the other, from the settings UI."""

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

    def clear_mouth_ref(self):
        self.settingsTab.mouthRef_lineEdit.clear()
        self.root.attr("mouthRef").set("")
        pm.displayInfo("Mouth reference cleared")

    def dockCloseEventTriggered(self):
        pyqt.deleteInstances(self, MayaQDockWidget)
