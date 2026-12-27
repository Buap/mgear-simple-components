"""Settings UI for the simple_robot_arm_01 component.

Hand written (no .ui compilation needed).
"""

from mgear.vendor.Qt import QtWidgets


def _double_spin(minimum, maximum, value, step=0.05, decimals=3):
    box = QtWidgets.QDoubleSpinBox()
    box.setDecimals(decimals)
    box.setMinimum(minimum)
    box.setMaximum(maximum)
    box.setSingleStep(step)
    box.setValue(value)
    return box


class Ui_Form(object):

    def setupUi(self, Form):
        Form.setObjectName("simple_robot_arm_01_settings")
        Form.resize(420, 640)

        main_layout = QtWidgets.QVBoxLayout(Form)

        # ------------------------------------------------ the hinges
        self.hinge_groupBox = QtWidgets.QGroupBox("Hinges")
        hinge_layout = QtWidgets.QVBoxLayout(self.hinge_groupBox)

        self.hinge_label = QtWidgets.QLabel(
            "Every joint keeps the orientation of its guide locator and "
            "turns around one axis of it. The last locator is the end of "
            "the arm and is not a hinge.")
        self.hinge_label.setWordWrap(True)
        hinge_layout.addWidget(self.hinge_label)

        # one row per hinge, filled in by the guide: how many there are is
        # only known once the guide is drawn
        self.axes_layout = QtWidgets.QFormLayout()
        hinge_layout.addLayout(self.axes_layout)

        self.match_pushButton = QtWidgets.QPushButton(
            "Match To Selected Joints")
        self.match_pushButton.setToolTip(
            "Select the joints of an existing arm, from the first hinge to "
            "the end joint - or only the first one, and the chain below it "
            "is followed. The guide locators are snapped onto them, "
            "orientation included, and each hinge takes the one rotate "
            "axis its joint has left unlocked.")
        hinge_layout.addWidget(self.match_pushButton)

        main_layout.addWidget(self.hinge_groupBox)

        # ------------------------------------------------ the elbow
        self.elbow_groupBox = QtWidgets.QGroupBox("Elbow")
        form = QtWidgets.QFormLayout(self.elbow_groupBox)

        self.elbow_comboBox = QtWidgets.QComboBox()
        self.elbow_comboBox.setToolTip(
            "Which hinge is the elbow: the one the limit below is put on "
            "and the one the pole vector steers. Auto picks the hinge that "
            "does the reaching: the one whose folding brings the end of "
            "the arm in the furthest.")
        form.addRow("Elbow Hinge", self.elbow_comboBox)

        self.elbowSide_comboBox = QtWidgets.QComboBox()
        self.elbowSide_comboBox.addItems(
            ["Auto, from the bend of the guide",
             "Positive turn of the hinge",
             "Negative turn of the hinge"])
        self.elbowSide_comboBox.setToolTip(
            "Which way the elbow folds. A guide drawn with the elbow bent "
            "says it by itself. A guide drawn straight cannot: pick the "
            "side here, and if the arm folds the wrong way, pick the "
            "other one.")
        form.addRow("Folds Towards", self.elbowSide_comboBox)

        self.elbowLimit_checkBox = QtWidgets.QCheckBox(
            "The Elbow Folds One Way Only")
        self.elbowLimit_checkBox.setChecked(True)
        self.elbowLimit_checkBox.setToolTip(
            "The elbow stops where the arm is stretched out and cannot "
            "bend back past it, like a human one. The limit holds in IK "
            "and on the FK control alike.")
        form.addRow(self.elbowLimit_checkBox)

        self.poleVector_checkBox = QtWidgets.QCheckBox(
            "Pole Vector Control")
        self.poleVector_checkBox.setChecked(True)
        self.poleVector_checkBox.setToolTip(
            "Build upv_ctl: with the blend on IK the elbow leans towards "
            "it. Off, the elbow is steered by the FK controls.")
        form.addRow(self.poleVector_checkBox)

        main_layout.addWidget(self.elbow_groupBox)

        # ------------------------------------------------ ik / fk
        self.ik_groupBox = QtWidgets.QGroupBox("IK / FK")
        form = QtWidgets.QFormLayout(self.ik_groupBox)

        self.blend_spinBox = _double_spin(0.0, 1.0, 1.0)
        self.blend_spinBox.setToolTip(
            "Starting value of the Fk/Ik Blend channel. 0 = FK, 1 = IK.")
        form.addRow("Default Fk/Ik Blend", self.blend_spinBox)

        self.tipRotation_checkBox = QtWidgets.QCheckBox(
            "The End Joint Turns Freely")
        self.tipRotation_checkBox.setChecked(True)
        self.tipRotation_checkBox.setToolTip(
            "On: the end of the arm gets a control of its own, free on all "
            "three axes, and follows the orientation of the IK control.\n"
            "Off: the end is rigid to the last hinge and the IK control "
            "only has translation.")
        form.addRow(self.tipRotation_checkBox)

        self.ctlSize_spinBox = _double_spin(0.01, 100.0, 1.0)
        form.addRow("Control Size", self.ctlSize_spinBox)

        main_layout.addWidget(self.ik_groupBox)

        # ------------------------------------------------ ik reference
        self.ikRefArray_groupBox = QtWidgets.QGroupBox(
            "IK Reference Array")
        ref_layout = QtWidgets.QHBoxLayout(self.ikRefArray_groupBox)

        self.ikRefArray_listWidget = QtWidgets.QListWidget()
        self.ikRefArray_listWidget.setDragDropOverwriteMode(True)
        self.ikRefArray_listWidget.setDragDropMode(
            QtWidgets.QAbstractItemView.InternalMove)
        self.ikRefArray_listWidget.setSelectionMode(
            QtWidgets.QAbstractItemView.ExtendedSelection)
        ref_layout.addWidget(self.ikRefArray_listWidget)

        button_layout = QtWidgets.QVBoxLayout()
        self.ikRefArrayAdd_pushButton = QtWidgets.QPushButton("<<")
        self.ikRefArrayRemove_pushButton = QtWidgets.QPushButton(">>")
        button_layout.addWidget(self.ikRefArrayAdd_pushButton)
        button_layout.addWidget(self.ikRefArrayRemove_pushButton)
        button_layout.addStretch(1)
        ref_layout.addLayout(button_layout)

        main_layout.addWidget(self.ikRefArray_groupBox)

        # ------------------------------------------------ note
        self.note_label = QtWidgets.QLabel(
            "<b>One chain, two layers.</b> The FK controls ride the solved "
            "arm in both modes. With the blend on IK a roll hinge still "
            "answers its FK control, and with the pole vector switched off "
            "the FK controls steer the elbow as well.<br><br>"
            "The rig needs the <b>simpleHingeIk</b> plug-in, in the "
            "<i>plugin</i> folder of this component. Put that folder on "
            "MAYA_PLUG_IN_PATH so a saved rig finds it again.")
        self.note_label.setWordWrap(True)
        main_layout.addWidget(self.note_label)

        main_layout.addStretch(1)
