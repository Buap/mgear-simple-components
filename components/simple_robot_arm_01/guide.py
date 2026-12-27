"""Guide Simple Robot Arm 01 module"""

from functools import partial

import maya.cmds as cmds
import maya.api.OpenMaya as om
import pymel.core as pm

from mgear.shifter.component import guide
from mgear.core import pyqt
from mgear.vendor.Qt import QtWidgets, QtCore

from maya.app.general.mayaMixin import MayaQWidgetDockableMixin
from maya.app.general.mayaMixin import MayaQDockWidget

from . import settingsUI as sui
from . import AXES, parse_axes


# guide info
AUTHOR = "simple components"
URL = ""
EMAIL = ""
VERSION = [1, 0, 0]
TYPE = "simple_robot_arm_01"
NAME = "arm"
DESCRIPTION = (
    "An IK/FK arm for a robot: a chain of hinges, every one of them turning "
    "around a single axis and nothing else.\n\n"
    "Locators:\n"
    "  - root, 0_loc ... : the hinges. The joint keeps the orientation of "
    "its locator, and the settings say which axis of it the hinge turns "
    "around\n"
    "  - the last locator : the end of the arm, where the IK control goes\n\n"
    "To follow a skeleton that already exists, select its joints and press "
    "Match To Selected Joints in the settings: the locators are snapped on "
    "them and every hinge takes the rotate axis its joint has left "
    "unlocked.\n\n"
    "The elbow folds one way only, like a human one: it stops where the "
    "arm is stretched out, in IK and in FK. Which way it folds is read off "
    "the guide, so draw it with the elbow bent. In IK the elbow leans "
    "towards the pole vector control.\n\n"
    "The FK controls ride the solved arm in both modes."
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

    def postInit(self):
        """Initialize the position for the guide"""

        self.save_transform = ["root", "#_loc"]
        self.addMinMax("#_loc", 1, -1)

    def addObjects(self):
        """Add the Guide Root and locators"""

        self.root = self.addRoot()
        self.locs = self.addLocMulti("#_loc", self.root)

        centers = [self.root]
        centers.extend(self.locs)
        self.dispcrv = self.addDispCurve("crv", centers)

        # The orientation of every locator is used as it is, so show it: the
        # hinge axis is one of these three.
        for loc in centers:
            self.add_ref_axis(loc, width=0.5)

    def addParameters(self):
        """Add the configurations settings"""

        # one letter per hinge, "x,x,y,z,y,y". A hinge the list does not
        # reach turns around z.
        self.pAxes = self.addParam("axes", "string", "")

        # which hinge is the elbow, -1 to pick the one that sits furthest
        # off the line from the first hinge to the end of the arm
        self.pElbow = self.addParam("elbow", "long", -1, -1, None)
        self.pElbowLimit = self.addParam("elbowLimit", "bool", True)
        # which way the elbow folds: 0 read off the bend of the guide,
        # 1 the positive turn of the elbow hinge, 2 the negative one
        self.pElbowSide = self.addParam("elbowSide", "long", 0, 0, 2)
        self.pPoleVector = self.addParam("poleVector", "bool", True)

        self.pBlend = self.addParam("blend", "double", 1.0, 0.0, 1.0)
        self.pTipRotation = self.addParam("tipRotation", "bool", True)
        self.pCtlSize = self.addParam("ctlSize", "double", 1.0, 0.01, 100.0)
        self.pIkRefArray = self.addParam("ikrefarray", "string", "")

        self.pUseIndex = self.addParam("useIndex", "bool", False)
        self.pParentJointIndex = self.addParam(
            "parentJointIndex", "long", -1, None, None)


##########################################################
# Matching a skeleton
##########################################################


def guide_elements(root):
    """The guide root and its chain locators, from the base to the tip."""

    root = pm.PyNode(root)
    prefix = root.nodeName()[:-len("root")]

    # each locator is the child of the one before it. Looked up through the
    # hierarchy and not by name: once the rig is built it has nodes of the
    # same names.
    elements = [root]
    while True:
        name = "%s%s_loc" % (prefix, len(elements) - 1)
        found = [c for c in elements[-1].getChildren(type="transform")
                 if c.nodeName() == name]
        if not found:
            break
        elements.append(found[0])

    return elements


def free_axis(joint):
    """The one axis a joint is left free to turn around, or None.

    The locked rotate channels are what says it. A joint with nothing
    locked may still be limited through its degrees of freedom, so those are
    looked at next.
    """

    free = [a for a in AXES if not joint.attr("r" + a).isLocked()]
    if len(free) == 1:
        return free[0]

    if joint.hasAttr("jointTypeX"):
        free = [a for a in AXES
                if joint.attr("jointType" + a.upper()).get()]
        if len(free) == 1:
            return free[0]

    return None


def match_guide_to_joints(root, joints=None):
    """Put the guide on a joint chain, and read the hinge axes off it.

    Every guide element is snapped on its joint, orientation included, and
    every hinge takes the rotate axis its joint has left unlocked.

    Arguments:
        root (dagNode or str): the guide root of the component.
        joints (list): the joints, from the first hinge to the end joint.
            One joint is enough: the chain below it is followed. The
            selection is used when nothing is given.

    Returns:
        list of str: the axis of every hinge.
    """

    root = pm.PyNode(root)
    elements = guide_elements(root)

    if joints is None:
        joints = pm.selected(type="joint")
    joints = [pm.PyNode(j) for j in joints]

    if len(joints) == 1:
        while len(joints) < len(elements):
            children = joints[-1].getChildren(type="joint")
            if not children:
                break
            joints.append(children[0])

    if len(joints) != len(elements):
        raise ValueError(
            "The guide has %s elements, %s hinges and the end of the arm, "
            "and %s joints were given. Draw the guide with %s locators to "
            "match this chain."
            % (len(elements), len(elements) - 1, len(joints),
               max(len(joints) - 1, 1)))

    # parents first, so every snap lands under a parent that is in place
    for element, joint in zip(elements, joints):
        world = om.MMatrix(pm.xform(joint, q=True, ws=True, m=True))
        parent = om.MMatrix(
            cmds.getAttr(element.longName() + ".parentMatrix"))

        # only the position and the orientation: the size of the guide
        # stays what it is
        local = om.MTransformationMatrix(world * parent.inverse())
        rotation = local.rotation()
        rotation.reorderIt(element.attr("rotateOrder").get())

        pm.xform(element, ws=True,
                 t=(world[12], world[13], world[14]))
        element.attr("rotate").set(
            [om.MAngle(v).asDegrees() for v in
             (rotation.x, rotation.y, rotation.z)])

    axes = parse_axes(root.attr("axes").get(), len(elements) - 1)
    for i, joint in enumerate(joints[:-1]):
        axis = free_axis(joint)
        if axis:
            axes[i] = axis
        else:
            pm.displayWarning(
                "%s does not have exactly one free rotate axis, so the "
                "hinge on it keeps %s." % (joint.nodeName(), axes[i].upper()))

    root.attr("axes").set(",".join(axes))

    return axes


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
        self.resize(420, 700)

    def create_componentControls(self):
        return

    def populate_componentControls(self):
        """Populate the controls values from the guide root attributes."""

        self.tabs.insertTab(1, self.settingsTab, "Component Settings")

        tab = self.settingsTab

        # one combo per hinge: the guide is drawn by now, so it is known how
        # many of them there are
        elements = guide_elements(self.root)
        axes = parse_axes(self.root.attr("axes").get(), len(elements) - 1)

        self.axis_comboBoxes = []
        for element, axis in zip(elements[:-1], axes):
            box = QtWidgets.QComboBox()
            box.addItems([a.upper() for a in AXES])
            box.setCurrentIndex(AXES.index(axis))
            tab.axes_layout.addRow(
                element.name().split("_", 2)[-1], box)
            self.axis_comboBoxes.append(box)

        # the first hinge never moves, so it is not offered as the elbow
        tab.elbow_comboBox.addItem("Auto")
        for element in elements[1:-1]:
            tab.elbow_comboBox.addItem(element.name().split("_", 2)[-1])
        tab.elbow_comboBox.setCurrentIndex(
            min(max(self.root.attr("elbow").get(), 0), len(elements) - 2))

        tab.elbowSide_comboBox.setCurrentIndex(
            self.root.attr("elbowSide").get())
        tab.elbowLimit_checkBox.setChecked(
            self.root.attr("elbowLimit").get())
        tab.poleVector_checkBox.setChecked(
            self.root.attr("poleVector").get())

        tab.blend_spinBox.setValue(self.root.attr("blend").get())
        tab.tipRotation_checkBox.setChecked(
            self.root.attr("tipRotation").get())
        tab.ctlSize_spinBox.setValue(self.root.attr("ctlSize").get())

        for item in self.root.attr("ikrefarray").get().split(","):
            if item:
                tab.ikRefArray_listWidget.addItem(item)

    def create_componentLayout(self):

        self.settings_layout = QtWidgets.QVBoxLayout()
        self.settings_layout.addWidget(self.tabs)
        self.settings_layout.addWidget(self.close_button)

        self.setLayout(self.settings_layout)

    def create_componentConnections(self):

        tab = self.settingsTab

        for box in self.axis_comboBoxes:
            box.currentIndexChanged.connect(self.update_axes)

        tab.match_pushButton.clicked.connect(self.match_selection)

        tab.elbow_comboBox.currentIndexChanged.connect(self.update_elbow)
        tab.elbowSide_comboBox.currentIndexChanged.connect(
            partial(self.updateComboBox, tab.elbowSide_comboBox,
                    "elbowSide"))

        for widget, attr in ((tab.elbowLimit_checkBox, "elbowLimit"),
                             (tab.poleVector_checkBox, "poleVector"),
                             (tab.tipRotation_checkBox, "tipRotation")):
            widget.stateChanged.connect(
                partial(self.updateCheck, widget, attr))

        for widget, attr in ((tab.blend_spinBox, "blend"),
                             (tab.ctlSize_spinBox, "ctlSize")):
            widget.valueChanged.connect(
                partial(self.updateSpinBox, widget, attr))

        tab.ikRefArrayAdd_pushButton.clicked.connect(
            partial(self.addItem2listWidget,
                    tab.ikRefArray_listWidget, "ikrefarray"))
        tab.ikRefArrayRemove_pushButton.clicked.connect(
            partial(self.removeSelectedFromListWidget,
                    tab.ikRefArray_listWidget, "ikrefarray"))
        tab.ikRefArray_listWidget.installEventFilter(self)

    # -----------------------------------------------------
    def update_axes(self, *args):
        """Write the hinge combos back into the `axes` setting."""

        self.root.attr("axes").set(
            ",".join(AXES[box.currentIndex()]
                     for box in self.axis_comboBoxes))

    def update_elbow(self, index):
        """The elbow combo: the first entry is Auto, then hinge 1, 2 ..."""

        self.root.attr("elbow").set(index if index > 0 else -1)

    def match_selection(self):
        """Snap the guide on the selected joints and take their axes."""

        try:
            axes = match_guide_to_joints(self.root)
        except ValueError as error:
            pm.displayWarning(str(error))
            return

        for box, axis in zip(self.axis_comboBoxes, axes):
            box.blockSignals(True)
            box.setCurrentIndex(AXES.index(axis))
            box.blockSignals(False)

    def eventFilter(self, sender, event):
        if event.type() == QtCore.QEvent.ChildRemoved:
            if sender == self.settingsTab.ikRefArray_listWidget:
                self.updateListAttr(sender, "ikrefarray")
            return True
        else:
            return QtWidgets.QDialog.eventFilter(self, sender, event)
