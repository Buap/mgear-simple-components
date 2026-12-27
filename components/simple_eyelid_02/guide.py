"""Guide Simple Eyelid 02 module"""

import math

from functools import partial

import pymel.core as pm
from pymel.core import datatypes

from mgear.shifter.component import guide
from mgear.core import transform, pyqt, icon
from mgear.vendor.Qt import QtWidgets, QtCore

from maya.app.general.mayaMixin import MayaQWidgetDockableMixin
from maya.app.general.mayaMixin import MayaQDockWidget

from . import settingsUI as sui


# guide info
AUTHOR = "Based on the 'simple eyelids' setup"
URL = ""
EMAIL = ""
VERSION = [2, 0, 0]
TYPE = "simple_eyelid_02"
NAME = "eyelid"
DESCRIPTION = (
    "Simple eyelid rig, version 2.\n\n"
    "Same as simple_eyelid_01, plus a circle control built on the module "
    "root. That control moves and scales the whole eye: the eyelids of this "
    "module and the eyeball of the eye_01 component set in 'eyeRef'.\n\n"
    "The module root is the center of the eyeball. The 4 locators define "
    "the rest position of the eyelid controls:\n"
    "  - upper / lower : the eyelids. Their POSITION sets the rest place on "
    "the eyeball and their local rotateX sets the maximum opening angle "
    "(rotate them around the module center to dial the open limit).\n"
    "  - inner / outer : the eye corners.\n\n"
    "After the build there are only controls and joints, no posers.\n"
    "Set 'eyeRef' to an eye_01 guide root to enable the look direction "
    "follow and the eye module drive."
)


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

    joint_names_description = ["upper", "lower", "inner", "outer"]

    # default guide layout, expressed in the guide root local space.
    # (offset, default local rotateX used as max opening angle)
    LOC_DEFAULTS = {
        "upper": ([0.0, 0.45, 0.9], -22.0),
        "lower": ([0.0, -0.38, 0.92], 14.0),
        "inner": ([-0.9, -0.02, 0.42], 0.0),
        "outer": ([0.9, -0.06, 0.42], 0.0),
    }

    def postInit(self):
        """Initialize the position for the guide"""
        self.save_transform = ["root", "upper", "lower", "inner", "outer"]

    def addObjects(self):
        """Add the Guide Root and locators"""

        self.root = self.addRoot()
        self.add_ref_axis(self.root, width=ref_axis_width(self.root))

        root_m = self.root.getMatrix(worldSpace=True)

        for name in ["upper", "lower", "inner", "outer"]:
            offset, rot_x = self.LOC_DEFAULTS[name]
            if name not in self.tra.keys():
                self.tra[name] = self._default_matrix(root_m, offset, rot_x)
            setattr(self, name, self.addLoc(name, self.root))

        # the lid locators use their own rotation, make it readable
        self.add_ref_axis(self.upper, width=ref_axis_width(self.upper))
        self.add_ref_axis(self.lower, width=ref_axis_width(self.lower))

        # live preview of where each lid stops when fully open
        for name in ["upper", "lower"]:
            self._add_open_preview(name, getattr(self, name))

    def _add_open_preview(self, name, loc):
        """Show the fully open position of a lid while placing the guide.

        The lid locator rotation is read as a rotation around the module
        center, so a group carrying that rotation and the locator offset
        lands exactly on the maximum opening position.
        """
        rot_grp = pm.group(empty=True, name=self.getName(name + "_openRot"))
        pm.parent(rot_grp, self.root, relative=True)
        pm.connectAttr(loc.attr("rotate"), rot_grp.attr("rotate"))

        marker = icon.guideLocatorIcon(
            rot_grp, self.getName(name + "_openMark"), color=21, width=0.25)
        pm.connectAttr(loc.attr("translate"), marker.attr("translate"))

        for att in ("tx", "ty", "tz", "rx", "ry", "rz", "sx", "sy", "sz", "v"):
            rot_grp.attr(att).lock()
            marker.attr(att).lock()

    def _default_matrix(self, root_m, offset, rot_x):
        """Build the default world matrix of a guide locator.

        The rotation is the guide root rotation plus a local rotateX. That
        rotateX is what the component reads as the maximum opening angle.
        """
        rot = datatypes.EulerRotation(
            [math.radians(rot_x), 0.0, 0.0], unit="radians"
        ).asMatrix()
        m = rot * root_m
        pos = transform.getOffsetPosition(self.root, offset)
        return transform.setMatrixPosition(m, pos)

    def addParameters(self):
        """Add the configurations settings"""

        # look at reference -------------------------------
        self.pEyeRef = self.addParam("eyeRef", "string", "")

        # eye control -------------------------------------
        self.pDriveEyeModule = self.addParam("driveEyeModule", "bool", True)
        self.pEyeCtlSize = self.addParam(
            "eyeCtlSize", "double", 1.0, 0.01, 100.0)
        self.pEyeCtlRotation = self.addParam("eyeCtlRotation", "bool", False)

        # behaviour ---------------------------------------
        self.pMoveSpeed = self.addParam("moveSpeed", "double", 1.0, 0.001, 50.0)
        self.pBlinkHeight = self.addParam("blinkHeight", "double", 0.5, 0, 1)

        # per control follow default values ---------------
        self.pFollowUpper = self.addParam("followUpper", "double", 0.6, 0, 1)
        self.pFollowLower = self.addParam("followLower", "double", 0.4, 0, 1)
        self.pFollowInner = self.addParam("followInner", "double", 0.15, 0, 1)
        self.pFollowOuter = self.addParam("followOuter", "double", 0.15, 0, 1)

        # static follow axis weighting --------------------
        self.pFollowUpMult = self.addParam(
            "followUpMult", "double", 1.0, -5.0, 5.0)
        self.pFollowSideMult = self.addParam(
            "followSideMult", "double", 0.6, -5.0, 5.0)

        self.pCtlSize = self.addParam("ctlSize", "double", 1.0, 0.01, 100.0)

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
        self.resize(400, 560)

    def create_componentControls(self):
        return

    def populate_componentControls(self):
        """Populate the controls values from the guide root attributes."""

        self.tabs.insertTab(1, self.settingsTab, "Component Settings")

        tab = self.settingsTab

        tab.eyeRef_lineEdit.setText(self.root.attr("eyeRef").get())

        tab.driveEyeModule_checkBox.setChecked(
            self.root.attr("driveEyeModule").get())
        tab.eyeCtlRotation_checkBox.setChecked(
            self.root.attr("eyeCtlRotation").get())
        tab.eyeCtlSize_spinBox.setValue(self.root.attr("eyeCtlSize").get())

        tab.moveSpeed_spinBox.setValue(self.root.attr("moveSpeed").get())
        tab.blinkHeight_spinBox.setValue(self.root.attr("blinkHeight").get())
        tab.ctlSize_spinBox.setValue(self.root.attr("ctlSize").get())

        tab.followUpper_spinBox.setValue(self.root.attr("followUpper").get())
        tab.followLower_spinBox.setValue(self.root.attr("followLower").get())
        tab.followInner_spinBox.setValue(self.root.attr("followInner").get())
        tab.followOuter_spinBox.setValue(self.root.attr("followOuter").get())

        tab.followUpMult_spinBox.setValue(self.root.attr("followUpMult").get())
        tab.followSideMult_spinBox.setValue(
            self.root.attr("followSideMult").get())

    def create_componentLayout(self):

        self.settings_layout = QtWidgets.QVBoxLayout()
        self.settings_layout.addWidget(self.tabs)
        self.settings_layout.addWidget(self.close_button)

        self.setLayout(self.settings_layout)

    def create_componentConnections(self):

        tab = self.settingsTab

        tab.eyeRef_pushButton.clicked.connect(
            partial(self.updateHostUI, tab.eyeRef_lineEdit, "eyeRef"))
        tab.eyeRefClear_pushButton.clicked.connect(self.clear_eye_ref)

        for widget, attr in [
            (tab.driveEyeModule_checkBox, "driveEyeModule"),
            (tab.eyeCtlRotation_checkBox, "eyeCtlRotation"),
        ]:
            widget.stateChanged.connect(
                partial(self.updateCheck, widget, attr))

        for widget, attr in [
            (tab.eyeCtlSize_spinBox, "eyeCtlSize"),
            (tab.moveSpeed_spinBox, "moveSpeed"),
            (tab.blinkHeight_spinBox, "blinkHeight"),
            (tab.ctlSize_spinBox, "ctlSize"),
            (tab.followUpper_spinBox, "followUpper"),
            (tab.followLower_spinBox, "followLower"),
            (tab.followInner_spinBox, "followInner"),
            (tab.followOuter_spinBox, "followOuter"),
            (tab.followUpMult_spinBox, "followUpMult"),
            (tab.followSideMult_spinBox, "followSideMult"),
        ]:
            widget.valueChanged.connect(
                partial(self.updateSpinBox, widget, attr))

    def clear_eye_ref(self):
        self.settingsTab.eyeRef_lineEdit.clear()
        self.root.attr("eyeRef").set("")
        pm.displayInfo("Eye reference cleared")

    def dockCloseEventTriggered(self):
        pyqt.deleteInstances(self, MayaQDockWidget)
