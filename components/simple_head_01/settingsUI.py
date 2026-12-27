"""Settings UI for the simple_head_01 component.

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
        Form.setObjectName("simple_head_01_settings")
        Form.resize(400, 480)

        main_layout = QtWidgets.QVBoxLayout(Form)

        # ------------------------------------------------ body reference
        self.bodyRef_groupBox = QtWidgets.QGroupBox("Body Space Reference")
        ref_layout = QtWidgets.QVBoxLayout(self.bodyRef_groupBox)

        self.bodyRef_label = QtWidgets.QLabel(
            "Guide root of the component the head orientation swings over "
            "to on the 'bodyOrient' channel, usually the chest or the body "
            "control. Leave it empty and the channel is not created.")
        self.bodyRef_label.setWordWrap(True)
        ref_layout.addWidget(self.bodyRef_label)

        self.bodyRef_lineEdit = QtWidgets.QLineEdit()
        self.bodyRef_lineEdit.setReadOnly(True)
        ref_layout.addWidget(self.bodyRef_lineEdit)

        btn_layout = QtWidgets.QHBoxLayout()
        self.bodyRef_pushButton = QtWidgets.QPushButton("Set From Selection")
        self.bodyRefClear_pushButton = QtWidgets.QPushButton("Clear")
        btn_layout.addWidget(self.bodyRef_pushButton)
        btn_layout.addWidget(self.bodyRefClear_pushButton)
        ref_layout.addLayout(btn_layout)

        main_layout.addWidget(self.bodyRef_groupBox)

        # ------------------------------------------------ behaviour
        self.behaviour_groupBox = QtWidgets.QGroupBox("Behaviour")
        form = QtWidgets.QFormLayout(self.behaviour_groupBox)

        self.aimToEnd_checkBox = QtWidgets.QCheckBox("Aim To End")
        self.aimToEnd_checkBox.setToolTip(
            "On: the head control aims its Y at the 'end' locator, the "
            "guide root's Z stays the forward reference.\n"
            "Off: the head control takes the guide root orientation as it "
            "is, and 'end' only sets where the tip joint goes.")
        form.addRow("", self.aimToEnd_checkBox)

        self.ctlSize_spinBox = _double_spin(0.01, 100.0, 1.0, 0.1)
        self.ctlSize_spinBox.setToolTip(
            "Control size, relative to the distance between the guide root "
            "and the 'end' locator.")
        form.addRow("Control Size", self.ctlSize_spinBox)

        main_layout.addWidget(self.behaviour_groupBox)

        # ------------------------------------------------ follow
        self.follow_groupBox = QtWidgets.QGroupBox("Follow (default values)")
        follow_form = QtWidgets.QFormLayout(self.follow_groupBox)

        self.follow_label = QtWidgets.QLabel(
            "Starting values of the two channels on the settings control. "
            "They only switch the orientation, the head always rides its "
            "parent in position. 'world' overrides 'bodyOrient'.")
        self.follow_label.setWordWrap(True)
        follow_form.addRow(self.follow_label)

        self.worldDefault_spinBox = _double_spin(0.0, 1.0, 0.0)
        self.worldDefault_spinBox.setToolTip(
            "0 = the head orientation follows its parent, usually the "
            "neck.\n"
            "1 = the head keeps its orientation in world space while still "
            "being carried around by the neck.")
        follow_form.addRow("World", self.worldDefault_spinBox)

        self.bodyOrientDefault_spinBox = _double_spin(0.0, 1.0, 0.0)
        self.bodyOrientDefault_spinBox.setToolTip(
            "0 = the head orientation follows the parent.\n"
            "1 = the head orientation follows the body reference.\n"
            "No effect while 'world' is 1.")
        follow_form.addRow("Body Orient", self.bodyOrientDefault_spinBox)

        main_layout.addWidget(self.follow_groupBox)

        main_layout.addItem(
            QtWidgets.QSpacerItem(
                20, 40,
                QtWidgets.QSizePolicy.Minimum,
                QtWidgets.QSizePolicy.Expanding))

        QtCore.QMetaObject.connectSlotsByName(Form)
