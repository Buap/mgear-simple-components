"""Guide Simple Wheel 01 module"""

from functools import partial

import pymel.core as pm

from mgear.shifter.component import guide
from mgear.core import pyqt, transform
from mgear.vendor.Qt import QtWidgets, QtCore

from maya.app.general.mayaMixin import MayaQWidgetDockableMixin
from maya.app.general.mayaMixin import MayaQDockWidget

from . import settingsUI as sui


# guide info
AUTHOR = "Based on the reference wheel rig"
URL = ""
EMAIL = ""
VERSION = [1, 0, 0]
TYPE = "simple_wheel_01"
NAME = "wheel"
DESCRIPTION = (
    "A wheel that rolls itself when it is driven along the ground, steers, "
    "and can be spun by hand.\n\n"
    "Locators:\n"
    "  - root      : the hub, the centre of the wheel. The joint goes here\n"
    "  - bottom    : where the wheel touches the ground. Its distance from "
    "the root is the radius the roll is computed from, and it is where the "
    "main control is drawn\n"
    "  - direction : which way the wheel rolls forward. Only the direction "
    "matters, not how far away it is\n\n"
    "The wheel is placed by its contact point, not by its hub: that is the "
    "part that has to sit on the road, and the hub rides a radius above it.\n\n"
    "Drive the wheel along and it turns by itself: the distance it covers "
    "along the way it points, divided by its circumference. Steering, a "
    "manual spin, a brake and a reset for the roll that has piled up are "
    "channels on the UI host."
)


class Guide(guide.ComponentGuide):
    """Component Guide Class"""

    compType = TYPE
    compName = NAME
    description = DESCRIPTION

    author = AUTHOR
    url = URL
    email = EMAIL
    version = VERSION

    # a wheel of radius 1 sitting on the ground, rolling towards +Z
    LOC_DEFAULTS = {
        "bottom": [0.0, -1.0, 0.0],
        "direction": [0.0, 0.0, 1.0],
    }

    LOC_ORDER = ("bottom", "direction")

    def postInit(self):
        """Initialize the position for the guide"""

        self.save_transform = ["root"] + list(self.LOC_ORDER)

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

        # the radius, and the way the wheel rolls, both readable while the
        # guide is being placed
        self.dispcrv = self.addDispCurve("crv", [self.root, self.bottom])
        self.dircrv = self.addDispCurve("dirCrv", [self.root, self.direction])

    def addParameters(self):
        """Add the configurations settings"""

        self.pTweaks = self.addParam("tweakCtls", "bool", True)
        self.pAutoRoll = self.addParam("autoRoll", "double", 1.0, 0.0, 1.0)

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


class componentSettings(MayaQWidgetDockableMixin,
                        guide.componentMainSettings):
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
        self.resize(400, 420)

    def create_componentControls(self):
        return

    def populate_componentControls(self):
        """Populate the controls values from the guide root attributes."""

        self.tabs.insertTab(1, self.settingsTab, "Component Settings")

        tab = self.settingsTab

        tab.tweakCtls_checkBox.setChecked(self.root.attr("tweakCtls").get())
        tab.autoRoll_spinBox.setValue(self.root.attr("autoRoll").get())
        tab.ctlSize_spinBox.setValue(self.root.attr("ctlSize").get())

        # the radius is not a setting, it is read off the guide
        try:
            bottom = pm.PyNode(
                self.root.name().replace("_root", "_bottom"))
            radius = self.root.getTranslation(space="world").distanceTo(
                bottom.getTranslation(space="world"))
            tab.radius_label.setText(
                "Radius, measured from the guide: <b>%.4f</b>. Move the "
                "bottom locator to resize the wheel." % radius)
        except pm.MayaNodeError:
            pass

    def create_componentLayout(self):

        self.settings_layout = QtWidgets.QVBoxLayout()
        self.settings_layout.addWidget(self.tabs)
        self.settings_layout.addWidget(self.close_button)

        self.setLayout(self.settings_layout)

    def create_componentConnections(self):

        tab = self.settingsTab

        tab.tweakCtls_checkBox.stateChanged.connect(
            partial(self.updateCheck, tab.tweakCtls_checkBox, "tweakCtls"))

        for widget, attr in ((tab.autoRoll_spinBox, "autoRoll"),
                             (tab.ctlSize_spinBox, "ctlSize")):
            widget.valueChanged.connect(
                partial(self.updateSpinBox, widget, attr))
