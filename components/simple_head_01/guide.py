"""Guide Simple Head 01 module"""

from functools import partial

import pymel.core as pm

from mgear.shifter.component import guide
from mgear.core import transform, pyqt
from mgear.vendor.Qt import QtWidgets, QtCore

from maya.app.general.mayaMixin import MayaQWidgetDockableMixin
from maya.app.general.mayaMixin import MayaQDockWidget

from . import settingsUI as sui


# guide info
AUTHOR = "Based on the 'head' setup"
URL = ""
EMAIL = ""
VERSION = [1, 0, 0]
TYPE = "simple_head_01"
NAME = "head"
DESCRIPTION = (
    "Simple head rig.\n\n"
    "One head control with a space switch and a small settings control "
    "holding the follow channels.\n\n"
    "The guide root is the head joint, 'end' is the tip of the head and "
    "'settings' places the settings control. That is the job the poser "
    "nodes do in the source rig.\n\n"
    "The head always rides its parent, usually the neck, in position. Only "
    "the orientation is switched: 'world' keeps it in world space, "
    "'bodyOrient' swings it over to the body reference and only has an "
    "effect while 'world' is off. Set 'bodyRef' to the guide root of the "
    "component that should give the body space, leave it empty to drop the "
    "channel.\n\n"
    "The jaw and the lips are not part of this component, use mGear's "
    "mouth component for them."
)


def ref_axis_width(loc, width=0.5):
    """Width to ask add_ref_axis for, so the axis is not drawn squared.

    mGear's add_ref_axis freezes the locator world scale into the points of
    the axis curve and then parents that shape back under the same locator,
    so the drawn axis picks up the world scale a second time. On a guide
    sitting deep in a scaled hierarchy that is the difference between an
    axis half a unit long and one fifty units long. Dividing the requested
    width by the scale once cancels the extra factor and leaves the axis the
    same relative size as on every other mGear guide.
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

    joint_names_description = ["head", "end"]

    # default guide layout, in the guide root local space
    LOC_DEFAULTS = {
        "end": [0.0, 1.0, 0.0],
        "settings": [0.863, 0.703, 0.0],
    }

    LOCATORS = ["end", "settings"]

    def postInit(self):
        """Initialize the position for the guide"""
        self.save_transform = ["root"] + self.LOCATORS

    def addObjects(self):
        """Add the Guide Root and locators"""

        self.root = self.addRoot()
        self.add_ref_axis(self.root, width=ref_axis_width(self.root))

        for name in self.LOCATORS:
            pos = transform.getOffsetPosition(
                self.root, self.LOC_DEFAULTS[name])
            setattr(self, name, self.addLoc(name, self.root, pos))

    def addParameters(self):
        """Add the configurations settings"""

        # body space reference -----------------------------
        self.pBodyRef = self.addParam("bodyRef", "string", "")

        # behaviour ---------------------------------------
        self.pAimToEnd = self.addParam("aimToEnd", "bool", True)
        self.pCtlSize = self.addParam("ctlSize", "double", 1.0, 0.01, 100.0)

        # follow default values ---------------------------
        self.pWorldDefault = self.addParam("worldDefault", "double", 0.0, 0, 1)
        self.pBodyOrientDefault = self.addParam(
            "bodyOrientDefault", "double", 0.0, 0, 1)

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
        self.resize(400, 480)

    def create_componentControls(self):
        return

    def populate_componentControls(self):
        """Populate the controls values from the guide root attributes."""

        self.tabs.insertTab(1, self.settingsTab, "Component Settings")

        tab = self.settingsTab

        tab.bodyRef_lineEdit.setText(self.root.attr("bodyRef").get())

        tab.aimToEnd_checkBox.setChecked(self.root.attr("aimToEnd").get())
        tab.ctlSize_spinBox.setValue(self.root.attr("ctlSize").get())

        tab.worldDefault_spinBox.setValue(
            self.root.attr("worldDefault").get())
        tab.bodyOrientDefault_spinBox.setValue(
            self.root.attr("bodyOrientDefault").get())

    def create_componentLayout(self):

        self.settings_layout = QtWidgets.QVBoxLayout()
        self.settings_layout.addWidget(self.tabs)
        self.settings_layout.addWidget(self.close_button)

        self.setLayout(self.settings_layout)

    def create_componentConnections(self):

        tab = self.settingsTab

        tab.bodyRef_pushButton.clicked.connect(
            partial(self.updateHostUI, tab.bodyRef_lineEdit, "bodyRef"))
        tab.bodyRefClear_pushButton.clicked.connect(self.clear_body_ref)

        for widget, attr in [
            (tab.ctlSize_spinBox, "ctlSize"),
            (tab.worldDefault_spinBox, "worldDefault"),
            (tab.bodyOrientDefault_spinBox, "bodyOrientDefault"),
        ]:
            widget.valueChanged.connect(
                partial(self.updateSpinBox, widget, attr))

        tab.aimToEnd_checkBox.stateChanged.connect(
            partial(self.updateCheck, tab.aimToEnd_checkBox, "aimToEnd"))

    def clear_body_ref(self):
        self.settingsTab.bodyRef_lineEdit.clear()
        self.root.attr("bodyRef").set("")
        pm.displayInfo("Body reference cleared")

    def dockCloseEventTriggered(self):
        pyqt.deleteInstances(self, MayaQDockWidget)
