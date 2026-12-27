"""Guide Simple Robot Leg 01 module"""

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

# the part every hinge of the chain plays, in order
ROLES = ("hip 1", "hip 2", "thigh roll", "knee", "ankle", "foot")
TYPE = "simple_robot_leg_01"
NAME = "leg"
DESCRIPTION = (
    "The leg of a robot on standard Maya nodes, no plug-in: an IK/FK chain "
    "of hinges, every one of them turning around a single axis.\n\n"
    "Locators, in this order, every one of them a hinge:\n"
    "  - root   : hip, the first hinge\n"
    "  - 0_loc  : hip, the second hinge. The thigh starts here\n"
    "  - 1_loc  : hip, the third hinge: the roll of the thigh\n"
    "  - 2_loc  : the knee\n"
    "  - 3_loc  : the ankle. The IK control goes here\n"
    "  - 4_loc... : what else the foot has, up to two more hinges\n\n"
    "Every hinge keeps the orientation of its locator, and the settings "
    "say which axis of it the hinge turns around. To follow a skeleton "
    "that already exists, select its joints in order - all of them, a leg "
    "tends to have side branches - and press Match To Selected Joints.\n\n"
    "The IK is Maya's own two bone solver with a pole vector, read back "
    "into the hinges. The knee folds one way only, and the foot keeps the "
    "orientation of the IK control."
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
        # three hip hinges, the knee and the ankle: the root and four
        # locators at the least, and two more for a foot at the most
        self.addMinMax("#_loc", 4, 6)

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

        # one letter per hinge, "x,x,z,z,z,x". A hinge the list does not
        # reach turns around z.
        self.pAxes = self.addParam("axes", "string", "")

        self.pKneeLimit = self.addParam("kneeLimit", "bool", True)
        # which way the knee folds: 0 read off the bend of the guide,
        # 1 the positive turn of the knee hinge, 2 the negative one
        self.pKneeSide = self.addParam("kneeSide", "long", 0, 0, 2)
        # the pole vector control rides the IK control, so the knee turns
        # with the foot
        self.pUpvFollow = self.addParam("upvFollow", "bool", True)
        # the IK control sits under the global control of the rig and not
        # under what the leg hangs off, so the foot stays put when the hips
        # move. The IK reference array, when it lists anything, wins.
        self.pIkGlobal = self.addParam("ikGlobal", "bool", True)

        self.pBlend = self.addParam("blend", "double", 1.0, 0.0, 1.0)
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
    takes the rotate axis its joint has left unlocked.

    Arguments:
        root (dagNode or str): the guide root of the component.
        joints (list): the joints, one per guide element, from the first
            hip hinge to the last hinge of the foot. All of them have to be
            given: the skeleton of a leg tends to have side branches, and
            which child is the leg cannot be guessed. The selection is used
            when nothing is given.

    Returns:
        list of str: the axis of every hinge.
    """

    root = pm.PyNode(root)
    elements = guide_elements(root)

    if joints is None:
        joints = pm.selected(type="joint")
    joints = [pm.PyNode(j) for j in joints]

    if len(joints) != len(elements):
        raise ValueError(
            "The guide has %s elements, all of them hinges, and %s joints "
            "were given. Select the joints of the leg one by one, from the "
            "first hip hinge to the last hinge of the foot, or draw the "
            "guide with %s locators to match this chain."
            % (len(elements), len(joints), max(len(joints) - 1, 4)))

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

    axes = parse_axes(root.attr("axes").get(), len(elements))
    for i, joint in enumerate(joints):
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
        axes = parse_axes(self.root.attr("axes").get(), len(elements))

        self.axis_comboBoxes = []
        for i, (element, axis) in enumerate(zip(elements, axes)):
            box = QtWidgets.QComboBox()
            box.addItems([a.upper() for a in AXES])
            box.setCurrentIndex(AXES.index(axis))
            tab.axes_layout.addRow(
                "%s, %s" % (element.name().split("_", 2)[-1],
                            ROLES[min(i, len(ROLES) - 1)]), box)
            self.axis_comboBoxes.append(box)

        tab.kneeSide_comboBox.setCurrentIndex(
            self.root.attr("kneeSide").get())
        tab.kneeLimit_checkBox.setChecked(
            self.root.attr("kneeLimit").get())
        tab.upvFollow_checkBox.setChecked(
            self.root.attr("upvFollow").get())
        # a guide drawn before the setting existed builds with it on
        if self.root.hasAttr("ikGlobal"):
            tab.ikGlobal_checkBox.setChecked(
                self.root.attr("ikGlobal").get())
        else:
            tab.ikGlobal_checkBox.setEnabled(False)

        tab.blend_spinBox.setValue(self.root.attr("blend").get())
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

        tab.kneeSide_comboBox.currentIndexChanged.connect(
            partial(self.updateComboBox, tab.kneeSide_comboBox,
                    "kneeSide"))

        for widget, attr in ((tab.kneeLimit_checkBox, "kneeLimit"),
                             (tab.upvFollow_checkBox, "upvFollow"),
                             (tab.ikGlobal_checkBox, "ikGlobal")):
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
