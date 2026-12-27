"""Guide Simple Jaw Lips 01 module"""

from functools import partial

import pymel.core as pm

from mgear.shifter.component import guide
from mgear.core import transform, pyqt
from mgear.vendor.Qt import QtWidgets, QtCore

from maya.app.general.mayaMixin import MayaQWidgetDockableMixin
from maya.app.general.mayaMixin import MayaQDockWidget

# the rim symmetry helpers are shared with the lips only component
from simple_lips_01.guide import mirror_locators, ref_axis_width

from . import settingsUI as sui


# guide info
AUTHOR = "Based on the 'simple lips' setup and mGear's mouth_01"
URL = ""
EMAIL = ""
VERSION = [1, 0, 0]
TYPE = "simple_jaw_lips_01"
NAME = "jawLips"
DESCRIPTION = (
    "Jaw and lips in one component: the simple lips rim on top of the "
    "mouth_01 jaw rig.\n\n"
    "'jawpivot' is the jaw hinge, the point the jaw turns around, and 'jaw' "
    "hangs off it to place the jaw opening control. 'rotcenter' is the point "
    "the mouth twists around and the center the move control swings the rim "
    "around.\n\n"
    "'teethup' and 'teethlow' place the teeth controls. They are the lipup "
    "and liplow locators of mouth_01, renamed: the lip controls of that "
    "component are gone, the 8 point rim is the only lip control set.\n\n"
    "The rim needs no mouth reference anymore, the upper lips follow the "
    "upper jaw group and the lower lips the lower one, by the 'upperFollow', "
    "'lowerFollow' and 'cornerFollow' channels.\n\n"
    "Only one side of the rim has to be placed by hand: the component "
    "settings can copy it across to the other side."
)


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
        "jaw", "teethup", "teethlow",
        "upper", "lower", "cornerL", "cornerR",
        "upperL", "upperR", "lowerL", "lowerR",
    ]

    # default guide layout, in the guide root local space. The root sits on
    # the mouth center, so the jaw part of mouth_01 is placed relative to the
    # lips here: the rotation center behind them, the jaw below and in front.
    LOC_DEFAULTS = {
        "upper": [0.0, 0.62, 0.0],
        "lower": [0.0, -0.605, 0.0],
        "cornerL": [1.524, 0.0, 0.0],
        "cornerR": [-1.524, 0.0, 0.0],
        "upperL": [0.786, 0.453, 0.0],
        "upperR": [-0.786, 0.453, 0.0],
        "lowerL": [0.788, -0.443, 0.0],
        "lowerR": [-0.788, -0.443, 0.0],
        "rotcenter": [0.0, 0.0, -1.0748],
        "jawpivot": [0.0, -0.8094, -3.2831],
        "jaw": [0.0, -1.9639, -0.2239],
        "teethup": [0.0, 0.35, -0.4519],
        "teethlow": [0.0, -0.35, -0.4519],
    }

    # the mouth rim, in order
    RIM = ["upper", "upperL", "cornerL", "lowerL",
           "lower", "lowerR", "cornerR", "upperR"]

    # the jaw locators, in the order they are saved
    JAW = ["rotcenter", "jawpivot", "jaw", "teethup", "teethlow"]

    def postInit(self):
        """Initialize the position for the guide"""
        self.save_transform = ["root"] + list(self.JAW) + list(self.RIM)

    def addObjects(self):
        """Add the Guide Root and locators"""

        self.root = self.addRoot()
        self.add_ref_axis(self.root, width=ref_axis_width(self.root))

        # ---------------------------------------------- jaw
        self.rotcenter = self.addLoc(
            "rotcenter", self.root, self._pos("rotcenter"))
        # the hinge first, the control marker hangs off it
        self.jawpivot = self.addLoc(
            "jawpivot", self.root, self._pos("jawpivot"))
        self.jaw = self.addLoc("jaw", self.jawpivot, self._pos("jaw"))
        self.teethup = self.addLoc(
            "teethup", self.rotcenter, self._pos("teethup"))
        self.teethlow = self.addLoc(
            "teethlow", self.rotcenter, self._pos("teethlow"))

        # ---------------------------------------------- lip rim
        for name in self.RIM:
            setattr(self, name, self.addLoc(name, self.root, self._pos(name)))

        # ---------------------------------------------- display curves
        for centers in ([self.root, self.rotcenter],
                        [self.root, self.jawpivot],
                        [self.jawpivot, self.jaw],
                        [self.rotcenter, self.teethup],
                        [self.rotcenter, self.teethlow]):
            self.dispcrv = self.addDispCurve("crv", centers)

    def _pos(self, name):
        """Default position of a locator, in the guide root space."""
        return transform.getOffsetPosition(self.root, self.LOC_DEFAULTS[name])

    def addParameters(self):
        """Add the configurations settings"""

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

    def dockCloseEventTriggered(self):
        pyqt.deleteInstances(self, MayaQDockWidget)
