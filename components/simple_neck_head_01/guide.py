"""Guide Simple Neck Head 01 module"""

from functools import partial

from mgear.shifter.component import guide
from mgear.core import transform, pyqt
from mgear.vendor.Qt import QtWidgets, QtCore

from maya.app.general.mayaMixin import MayaQWidgetDockableMixin
from maya.app.general.mayaMixin import MayaQDockWidget

from . import settingsUI as sui


# guide info
AUTHOR = "Based on the Advanced Skeleton neck and head"
URL = ""
EMAIL = ""
VERSION = [1, 0, 0]
TYPE = "simple_neck_head_01"
NAME = "neck"
DESCRIPTION = (
    "Neck and head, the way an Advanced Skeleton rig has them.\n\n"
    "The guide root is the base of the neck, 'head' the head joint and "
    "'end' the tip of the head. The guide root's Z is the forward "
    "direction. 'division' neck joints are spread evenly from the root to "
    "the head.\n\n"
    "One neck control turns the whole neck: its rotation is shared out over "
    "the neck joints, 'bias' (-10 to 10) moves the share towards the base "
    "or towards the head. Every neck joint past the first has its own FK "
    "control, shown by 'inbetweenVis'.\n\n"
    "'Global' (0 to 10) on the head control holds the head orientation in "
    "world space, the head still rides the neck in position.\n\n"
    "Joints are oriented X down the chain, Y forward, like the source rig, "
    "and the controls rotate in zyx."
)


def ref_axis_width(loc, width=0.5):
    """Width to ask add_ref_axis for, so the axis is not drawn squared.

    See simple_head_01: add_ref_axis bakes the world scale into the axis
    curve and then parents it back under the scaled locator.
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

    # default guide layout, in the guide root local space
    LOC_DEFAULTS = {
        "head": [0.0, 1.5, 0.0],
        "end": [0.0, 3.0, 0.0],
    }

    LOCATORS = ["head", "end"]

    def postInit(self):
        """Initialize the position for the guide"""
        self.save_transform = ["root"] + self.LOCATORS

    def addObjects(self):
        """Add the Guide Root and locators"""

        self.root = self.addRoot()
        self.add_ref_axis(self.root, width=ref_axis_width(self.root))

        parent = self.root
        for name in self.LOCATORS:
            pos = transform.getOffsetPosition(
                self.root, self.LOC_DEFAULTS[name])
            loc = self.addLoc(name, parent, pos)
            setattr(self, name, loc)
            parent = loc

        self.dispcrv = self.addDispCurve(
            "crv", [self.root, self.head, self.end])

    def addParameters(self):
        """Add the configurations settings"""

        self.pDivision = self.addParam("division", "long", 3, 1, 32)
        self.pCtlSize = self.addParam("ctlSize", "double", 1.0, 0.01, 100.0)
        self.pAsCompatible = self.addParam("asCompatible", "bool", True)

        # default values of the animation channels
        self.pBiasDefault = self.addParam(
            "biasDefault", "double", 0.0, -10, 10)
        self.pGlobalDefault = self.addParam(
            "globalDefault", "double", 0.0, 0, 10)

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
        self.resize(400, 360)

    def create_componentControls(self):
        return

    def populate_componentControls(self):
        """Populate the controls values from the guide root attributes."""

        self.tabs.insertTab(1, self.settingsTab, "Component Settings")

        tab = self.settingsTab
        tab.division_spinBox.setValue(self.root.attr("division").get())
        tab.ctlSize_spinBox.setValue(self.root.attr("ctlSize").get())
        tab.biasDefault_spinBox.setValue(self.root.attr("biasDefault").get())
        tab.globalDefault_spinBox.setValue(
            self.root.attr("globalDefault").get())
        tab.asCompatible_checkBox.setChecked(
            self.root.attr("asCompatible").get())

    def create_componentLayout(self):

        self.settings_layout = QtWidgets.QVBoxLayout()
        self.settings_layout.addWidget(self.tabs)
        self.settings_layout.addWidget(self.close_button)

        self.setLayout(self.settings_layout)

    def create_componentConnections(self):

        tab = self.settingsTab
        for widget, attr in [
            (tab.division_spinBox, "division"),
            (tab.ctlSize_spinBox, "ctlSize"),
            (tab.biasDefault_spinBox, "biasDefault"),
            (tab.globalDefault_spinBox, "globalDefault"),
        ]:
            widget.valueChanged.connect(
                partial(self.updateSpinBox, widget, attr))

        tab.asCompatible_checkBox.stateChanged.connect(
            partial(self.updateCheck, tab.asCompatible_checkBox,
                    "asCompatible"))

    def dockCloseEventTriggered(self):
        pyqt.deleteInstances(self, MayaQDockWidget)
