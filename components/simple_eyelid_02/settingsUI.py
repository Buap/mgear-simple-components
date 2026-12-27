"""Settings UI for the simple_eyelid_02 component.

Hand written (no .ui compilation needed).
"""

from mgear.vendor.Qt import QtCore, QtWidgets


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
        Form.setObjectName("simple_eyelid_02_settings")
        Form.resize(400, 560)

        main_layout = QtWidgets.QVBoxLayout(Form)

        # ------------------------------------------------ eye reference
        self.eyeRef_groupBox = QtWidgets.QGroupBox("Eye Look Reference")
        ref_layout = QtWidgets.QVBoxLayout(self.eyeRef_groupBox)

        self.eyeRef_label = QtWidgets.QLabel(
            "Guide root of the eye_01 component driving the look direction. "
            "The eye control below moves and scales that module too.")
        self.eyeRef_label.setWordWrap(True)
        ref_layout.addWidget(self.eyeRef_label)

        self.eyeRef_lineEdit = QtWidgets.QLineEdit()
        self.eyeRef_lineEdit.setReadOnly(True)
        ref_layout.addWidget(self.eyeRef_lineEdit)

        btn_layout = QtWidgets.QHBoxLayout()
        self.eyeRef_pushButton = QtWidgets.QPushButton("Set From Selection")
        self.eyeRefClear_pushButton = QtWidgets.QPushButton("Clear")
        btn_layout.addWidget(self.eyeRef_pushButton)
        btn_layout.addWidget(self.eyeRefClear_pushButton)
        ref_layout.addLayout(btn_layout)

        main_layout.addWidget(self.eyeRef_groupBox)

        # ------------------------------------------------ eye control
        self.eyeCtl_groupBox = QtWidgets.QGroupBox("Eye Control")
        eye_form = QtWidgets.QFormLayout(self.eyeCtl_groupBox)

        self.eyeCtl_label = QtWidgets.QLabel(
            "Circle control built on the module root. It moves and scales "
            "the whole eye: the eyelids of this module and the eyeball of "
            "the referenced eye module.")
        self.eyeCtl_label.setWordWrap(True)
        eye_form.addRow(self.eyeCtl_label)

        self.eyeCtlSize_spinBox = _double_spin(0.01, 100.0, 1.0, 0.1)
        self.eyeCtlSize_spinBox.setToolTip(
            "Size of the circle, relative to the eyeball radius read from "
            "the guide locators.")
        eye_form.addRow("Eye Control Size", self.eyeCtlSize_spinBox)

        self.driveEyeModule_checkBox = QtWidgets.QCheckBox(
            "Drive the referenced eye module")
        self.driveEyeModule_checkBox.setToolTip(
            "On: the eye module set above rides the eye control, so the "
            "eyeball, its controls and its look at target move and scale "
            "with the eyelids.\n"
            "Off: the control only drives what this module builds.")
        eye_form.addRow("", self.driveEyeModule_checkBox)

        self.eyeCtlRotation_checkBox = QtWidgets.QCheckBox(
            "Rotation channels")
        self.eyeCtlRotation_checkBox.setToolTip(
            "Off by default: the eye control only has translate and scale.\n"
            "On: the rotate channels are keyable too, so the whole eye can "
            "be tilted in its socket.")
        eye_form.addRow("", self.eyeCtlRotation_checkBox)

        main_layout.addWidget(self.eyeCtl_groupBox)

        # ------------------------------------------------ behaviour
        self.behaviour_groupBox = QtWidgets.QGroupBox("Behaviour")
        form = QtWidgets.QFormLayout(self.behaviour_groupBox)

        self.moveSpeed_spinBox = _double_spin(0.001, 50.0, 1.0, 0.1)
        self.moveSpeed_spinBox.setToolTip(
            "Control translation to eyelid rotation ratio.\n"
            "1.0 keeps the control under the mouse (1:1 on the eyeball "
            "surface).")
        form.addRow("Move Speed", self.moveSpeed_spinBox)

        self.blinkHeight_spinBox = _double_spin(0.0, 1.0, 0.5, 0.05)
        self.blinkHeight_spinBox.setToolTip(
            "Default blink meeting point.\n"
            "0 = close to the upper lid, 1 = close to the lower lid.")
        form.addRow("Blink Height", self.blinkHeight_spinBox)

        self.ctlSize_spinBox = _double_spin(0.01, 100.0, 1.0, 0.1)
        self.ctlSize_spinBox.setToolTip(
            "Size of the eyelid and corner control icons.")
        form.addRow("Control Size", self.ctlSize_spinBox)

        main_layout.addWidget(self.behaviour_groupBox)

        # ------------------------------------------------ follow
        self.follow_groupBox = QtWidgets.QGroupBox(
            "Look Direction Follow (default values)")
        follow_form = QtWidgets.QFormLayout(self.follow_groupBox)

        self.followUpper_spinBox = _double_spin(0.0, 1.0, 0.6, 0.05)
        follow_form.addRow("Upper Lid", self.followUpper_spinBox)

        self.followLower_spinBox = _double_spin(0.0, 1.0, 0.4, 0.05)
        follow_form.addRow("Lower Lid", self.followLower_spinBox)

        self.followInner_spinBox = _double_spin(0.0, 1.0, 0.15, 0.05)
        follow_form.addRow("Inner Corner", self.followInner_spinBox)

        self.followOuter_spinBox = _double_spin(0.0, 1.0, 0.15, 0.05)
        follow_form.addRow("Outer Corner", self.followOuter_spinBox)

        follow_form.addRow(QtWidgets.QLabel(""))

        self.followUpMult_spinBox = _double_spin(-5.0, 5.0, 1.0, 0.05)
        self.followUpMult_spinBox.setToolTip(
            "Static multiplier applied to the vertical (up/down) part of the "
            "look direction follow.")
        follow_form.addRow("Vertical Multiplier", self.followUpMult_spinBox)

        self.followSideMult_spinBox = _double_spin(-5.0, 5.0, 0.6, 0.05)
        self.followSideMult_spinBox.setToolTip(
            "Static multiplier applied to the horizontal (left/right) part of "
            "the look direction follow.")
        follow_form.addRow("Horizontal Multiplier", self.followSideMult_spinBox)

        main_layout.addWidget(self.follow_groupBox)

        main_layout.addItem(
            QtWidgets.QSpacerItem(
                20, 40,
                QtWidgets.QSizePolicy.Minimum,
                QtWidgets.QSizePolicy.Expanding))

        QtCore.QMetaObject.connectSlotsByName(Form)
