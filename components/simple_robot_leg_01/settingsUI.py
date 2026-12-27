"""Settings UI for the simple_robot_leg_01 component.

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
        Form.setObjectName("simple_robot_leg_01_settings")
        Form.resize(420, 680)

        main_layout = QtWidgets.QVBoxLayout(Form)

        # ------------------------------------------------ the hinges
        self.hinge_groupBox = QtWidgets.QGroupBox("Hinges")
        hinge_layout = QtWidgets.QVBoxLayout(self.hinge_groupBox)

        self.hinge_label = QtWidgets.QLabel(
            "The chain is a leg, in this order: two hip hinges, the roll "
            "of the thigh, the knee, the ankle, then what else the foot "
            "has. Every locator is a hinge: the joint keeps the "
            "orientation of its locator and turns around one axis of it.")
        self.hinge_label.setWordWrap(True)
        hinge_layout.addWidget(self.hinge_label)

        # one row per hinge, filled in by the guide: how many there are is
        # only known once the guide is drawn
        self.axes_layout = QtWidgets.QFormLayout()
        hinge_layout.addLayout(self.axes_layout)

        self.match_pushButton = QtWidgets.QPushButton(
            "Match To Selected Joints")
        self.match_pushButton.setToolTip(
            "Select the joints of an existing leg one by one, from the "
            "first hip hinge to the last hinge of the foot - all of them, "
            "side branches left out. The guide locators are snapped onto "
            "them, orientation included, and each hinge takes the one "
            "rotate axis its joint has left unlocked.")
        hinge_layout.addWidget(self.match_pushButton)

        main_layout.addWidget(self.hinge_groupBox)

        # ------------------------------------------------ the knee
        self.knee_groupBox = QtWidgets.QGroupBox("Knee")
        form = QtWidgets.QFormLayout(self.knee_groupBox)

        self.kneeSide_comboBox = QtWidgets.QComboBox()
        self.kneeSide_comboBox.addItems(
            ["Auto, from the bend of the guide",
             "Positive turn of the hinge",
             "Negative turn of the hinge"])
        self.kneeSide_comboBox.setToolTip(
            "Which way the knee folds. A guide drawn with the knee bent "
            "says it by itself. A guide drawn straight cannot: pick the "
            "side here, and if the leg folds the wrong way, pick the "
            "other one.")
        form.addRow("Folds Towards", self.kneeSide_comboBox)

        self.kneeLimit_checkBox = QtWidgets.QCheckBox(
            "The Knee Folds One Way Only")
        self.kneeLimit_checkBox.setChecked(True)
        self.kneeLimit_checkBox.setToolTip(
            "The FK control of the knee stops where the leg is stretched "
            "out. The IK never folds the knee back either way.")
        form.addRow(self.kneeLimit_checkBox)

        self.upvFollow_checkBox = QtWidgets.QCheckBox(
            "The Pole Vector Rides The IK Control")
        self.upvFollow_checkBox.setChecked(True)
        self.upvFollow_checkBox.setToolTip(
            "On: turning the foot turns the knee with it. The hinges of a "
            "foot cannot turn it about the shin, so this is what lets the "
            "foot face where the IK control faces.\n"
            "Off: the pole vector control stays with the body.")
        form.addRow(self.upvFollow_checkBox)

        main_layout.addWidget(self.knee_groupBox)

        # ------------------------------------------------ ik / fk
        self.ik_groupBox = QtWidgets.QGroupBox("IK / FK")
        form = QtWidgets.QFormLayout(self.ik_groupBox)

        self.blend_spinBox = _double_spin(0.0, 1.0, 1.0)
        self.blend_spinBox.setToolTip(
            "Starting value of the Fk/Ik Blend channel. 0 = FK, 1 = IK.")
        form.addRow("Default Fk/Ik Blend", self.blend_spinBox)

        self.ikGlobal_checkBox = QtWidgets.QCheckBox(
            "The Foot Stays Put When The Hips Move")
        self.ikGlobal_checkBox.setChecked(True)
        self.ikGlobal_checkBox.setToolTip(
            "On: the IK control sits under the global control of the rig, "
            "so moving what the leg hangs off leaves the foot where it "
            "is.\n"
            "Off: the IK control goes along with what the leg hangs off.\n"
            "Spaces listed in the IK Reference Array below take over from "
            "either.")
        form.addRow(self.ikGlobal_checkBox)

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
            "<b>Standard nodes only.</b> The IK is Maya's two bone solver "
            "with a pole vector, read back into the hinges, so the rig "
            "opens on any Maya with nothing to install.<br><br>"
            "With the blend on IK the foot keeps the orientation of the IK "
            "control while the leg moves above it.")
        self.note_label.setWordWrap(True)
        main_layout.addWidget(self.note_label)

        main_layout.addStretch(1)
