"""Guide Simple Ribbon 01 module"""

from functools import partial

import pymel.core as pm

from mgear.shifter.component import guide
from mgear.core import pyqt, transform
from mgear.vendor.Qt import QtWidgets, QtCore

from maya.app.general.mayaMixin import MayaQWidgetDockableMixin
from maya.app.general.mayaMixin import MayaQDockWidget

from . import settingsUI as sui


# guide info
AUTHOR = "Based on the reference ribbon rig"
URL = ""
EMAIL = ""
VERSION = [1, 0, 0]
TYPE = "simple_ribbon_01"
NAME = "ribbon"
DESCRIPTION = (
    "A nurbs ribbon stretched between two controls, with a row of joints "
    "riding its surface.\n\n"
    "Locators:\n"
    "  - root : the base of the ribbon\n"
    "  - tip  : the far end\n"
    "  - blade: which way the ribbon faces. Its normal is the +Z of the "
    "joints that ride the surface.\n\n"
    "The mid controls sit evenly between the root and the tip and bend the "
    "ribbon. The bezier layer adds a curve on top with a handle on every "
    "anchor, for shapes the drivers alone cannot reach.\n\n"
    "The joints squash when the ribbon is pulled: Auto Volume drives it from "
    "the length of the surface, Manual Volume by hand, and Gradual Volume "
    "moves the squash off the ends of the ribbon and into its middle."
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

    # the ribbon of a brand new component, laid along +X
    LOC_DEFAULTS = {"tip": [6.0, 0.0, 0.0]}

    def postInit(self):
        """Initialize the position for the guide"""

        self.save_transform = ["root", "tip"]
        self.save_blade = ["blade"]

    def addObjects(self):
        """Add the Guide Root, blade and locators"""

        self.root = self.addRoot()

        if "tip" not in self.tra.keys():
            self.tra["tip"] = transform.setMatrixPosition(
                self.root.getMatrix(worldSpace=True),
                transform.getOffsetPosition(self.root,
                                            self.LOC_DEFAULTS["tip"]))

        self.tip = self.addLoc("tip", self.root)
        self.blade = self.addBlade("blade", self.root, self.tip)

        self.dispcrv = self.addDispCurve("crv", [self.root, self.tip])

    def addParameters(self):
        """Add the configurations settings"""

        # ------------------------------------------------ layout
        self.pDriven = self.addParam("driven", "long", 5, 1, 100)
        self.pMidCtls = self.addParam("midCtls", "long", 1, 0, 20)
        self.pBezier = self.addParam("bezier", "bool", True)

        # 0 = one span per driver control, which is the least the skin needs;
        # more spans make a smoother ribbon
        self.pSpans = self.addParam("surfaceSpans", "long", 5, 0, 50)
        self.pWidth = self.addParam("ribbonWidth", "double", 0.2, 0.001, 100)
        self.pBezierOffset = self.addParam(
            "bezierCtlOffset", "double", 3.0, 0.0, 100.0)

        # ------------------------------------------------ volume
        self.pAutoVolume = self.addParam("autoVolume", "double", 1.0, 0.0, 1.0)
        self.pManualVolume = self.addParam(
            "manualVolume", "double", 0.0, -1.0, 5.0)
        self.pGradualVolume = self.addParam(
            "gradualVolume", "double", 0.0, 0.0, 1.0)
        self.pGradualIntensity = self.addParam(
            "gradualIntensity", "double", 0.0, -10.0, 10.0)
        self.pGradualSpread = self.addParam(
            "gradualSpread", "double", 0.0, -10.0, 10.0)

        # ------------------------------------------------ standard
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
        self.resize(400, 560)

    def create_componentControls(self):
        return

    def populate_componentControls(self):
        """Populate the controls values from the guide root attributes."""

        self.tabs.insertTab(1, self.settingsTab, "Component Settings")

        tab = self.settingsTab

        tab.driven_spinBox.setValue(self.root.attr("driven").get())
        tab.midCtls_spinBox.setValue(self.root.attr("midCtls").get())
        tab.surfaceSpans_spinBox.setValue(
            self.root.attr("surfaceSpans").get())
        tab.bezier_checkBox.setChecked(self.root.attr("bezier").get())

        for widget, attr in (
            (tab.ribbonWidth_spinBox, "ribbonWidth"),
            (tab.bezierCtlOffset_spinBox, "bezierCtlOffset"),
            (tab.autoVolume_spinBox, "autoVolume"),
            (tab.manualVolume_spinBox, "manualVolume"),
            (tab.gradualVolume_spinBox, "gradualVolume"),
            (tab.gradualIntensity_spinBox, "gradualIntensity"),
            (tab.gradualSpread_spinBox, "gradualSpread"),
            (tab.ctlSize_spinBox, "ctlSize"),
        ):
            widget.setValue(self.root.attr(attr).get())

    def create_componentLayout(self):

        self.settings_layout = QtWidgets.QVBoxLayout()
        self.settings_layout.addWidget(self.tabs)
        self.settings_layout.addWidget(self.close_button)

        self.setLayout(self.settings_layout)

    def create_componentConnections(self):

        tab = self.settingsTab

        for widget, attr in (
            (tab.driven_spinBox, "driven"),
            (tab.midCtls_spinBox, "midCtls"),
            (tab.surfaceSpans_spinBox, "surfaceSpans"),
            (tab.ribbonWidth_spinBox, "ribbonWidth"),
            (tab.bezierCtlOffset_spinBox, "bezierCtlOffset"),
            (tab.autoVolume_spinBox, "autoVolume"),
            (tab.manualVolume_spinBox, "manualVolume"),
            (tab.gradualVolume_spinBox, "gradualVolume"),
            (tab.gradualIntensity_spinBox, "gradualIntensity"),
            (tab.gradualSpread_spinBox, "gradualSpread"),
            (tab.ctlSize_spinBox, "ctlSize"),
        ):
            widget.valueChanged.connect(
                partial(self.updateSpinBox, widget, attr))

        tab.bezier_checkBox.stateChanged.connect(
            partial(self.updateCheck, tab.bezier_checkBox, "bezier"))
