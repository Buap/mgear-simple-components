"""Guide Simple Knuckle Boom 01 module"""

from functools import partial

from mgear.shifter.component import guide
from mgear.core import pyqt, transform
from mgear.vendor.Qt import QtWidgets, QtCore

from maya.app.general.mayaMixin import MayaQWidgetDockableMixin
from maya.app.general.mayaMixin import MayaQDockWidget

from . import settingsUI as sui


# guide info
AUTHOR = "Based on the reference lift rig"
URL = ""
EMAIL = ""
VERSION = [1, 0, 0]
TYPE = "simple_knuckle_boom_01"
NAME = "boom"
DESCRIPTION = (
    "The folding boom of a knuckle lift: three arms with a knuckle between "
    "each pair, driven by one IK control at the end of the last arm.\n\n"
    "Locators, one per hinge pin, in the order the boom unfolds:\n"
    "  - root  : the pin of the first arm, on the turntable\n"
    "  - knee0 : the far pin of the first arm, where the first knuckle "
    "hangs\n"
    "  - arm1  : the pin of the second arm, on the first knuckle\n"
    "  - knee1 : the far pin of the second arm, the second knuckle\n"
    "  - arm2  : the pin of the third arm, on the second knuckle\n"
    "  - end   : the point on the third arm the IK control pulls\n\n"
    "The boom is solved the way the reference rig solves it: one single "
    "chain IK over all six pins, with the knuckles locked on the arm "
    "below them. The arms share the unfolding between them, nothing limits "
    "them, so arms may pass through each other or the ground if the "
    "control is pulled there."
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

    # a folded boom on its side, unfolding towards +Z
    LOC_DEFAULTS = {
        "knee0": [0.0, 0.0, 4.0],
        "arm1": [0.0, 0.6, 4.0],
        "knee1": [0.0, 0.6, 0.0],
        "arm2": [0.0, 1.2, 0.0],
        "end": [0.0, 1.2, 4.0],
    }

    LOC_ORDER = ("knee0", "arm1", "knee1", "arm2", "end")

    def postInit(self):
        """Initialize the position for the guide"""

        self.save_transform = ["root"] + list(self.LOC_ORDER)

    def addObjects(self):
        """Add the Guide Root and locators"""

        self.root = self.addRoot()

        # each pin hangs under the one before, so moving a pin carries the
        # rest of the boom along
        parent = self.root
        for name in self.LOC_ORDER:
            if name not in self.tra.keys():
                self.tra[name] = transform.setMatrixPosition(
                    self.root.getMatrix(worldSpace=True),
                    transform.getOffsetPosition(
                        self.root, self.LOC_DEFAULTS[name]))
            loc = self.addLoc(name, parent)
            setattr(self, name, loc)
            parent = loc

        self.dispcrv = self.addDispCurve(
            "crv", [self.root] + [getattr(self, n) for n in self.LOC_ORDER])

    def addParameters(self):
        """Add the configurations settings"""

        self.pLockKnuckles = self.addParam("lockKnuckles", "bool", True)
        self.pIkGlobal = self.addParam("ikGlobal", "bool", True)
        self.pYawPivot = self.addParam("yawPivot", "bool", True)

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
        self.resize(400, 380)

    def create_componentControls(self):
        return

    def populate_componentControls(self):
        """Populate the controls values from the guide root attributes."""

        self.tabs.insertTab(1, self.settingsTab, "Component Settings")

        tab = self.settingsTab

        tab.lockKnuckles_checkBox.setChecked(
            self.root.attr("lockKnuckles").get())
        tab.ikGlobal_checkBox.setChecked(self.root.attr("ikGlobal").get())
        tab.yawPivot_checkBox.setChecked(self.root.attr("yawPivot").get())
        tab.ctlSize_spinBox.setValue(self.root.attr("ctlSize").get())

    def create_componentLayout(self):

        self.settings_layout = QtWidgets.QVBoxLayout()
        self.settings_layout.addWidget(self.tabs)
        self.settings_layout.addWidget(self.close_button)

        self.setLayout(self.settings_layout)

    def create_componentConnections(self):

        tab = self.settingsTab

        for widget, attr in ((tab.lockKnuckles_checkBox, "lockKnuckles"),
                             (tab.ikGlobal_checkBox, "ikGlobal"),
                             (tab.yawPivot_checkBox, "yawPivot")):
            widget.stateChanged.connect(
                partial(self.updateCheck, widget, attr))

        tab.ctlSize_spinBox.valueChanged.connect(
            partial(self.updateSpinBox, tab.ctlSize_spinBox, "ctlSize"))
