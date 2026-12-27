"""Settings UI for the simple_knuckle_boom_01 component.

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
        Form.setObjectName("simple_knuckle_boom_01_settings")
        Form.resize(400, 360)

        main_layout = QtWidgets.QVBoxLayout(Form)

        # ------------------------------------------------ the boom
        self.boom_groupBox = QtWidgets.QGroupBox("Boom")
        form = QtWidgets.QFormLayout(self.boom_groupBox)

        self.boom_label = QtWidgets.QLabel(
            "One single chain IK over all six pins, the way the reference "
            "rig solves the boom. Nothing limits the arms: pulled far enough "
            "they pass through each other or the ground.")
        self.boom_label.setWordWrap(True)
        form.addRow(self.boom_label)

        self.lockKnuckles_checkBox = QtWidgets.QCheckBox(
            "Knuckles Ride On The Arm Below")
        self.lockKnuckles_checkBox.setChecked(True)
        self.lockKnuckles_checkBox.setToolTip(
            "On, the knuckle joints of the IK chain have their rotation "
            "locked, as in the reference rig: each knuckle stays fixed on "
            "the arm below it and only its upper pin turns. Off, the solver "
            "shares the turn evenly between both pins of each knuckle.")
        form.addRow(self.lockKnuckles_checkBox)

        main_layout.addWidget(self.boom_groupBox)

        # ------------------------------------------------ controls
        self.ctl_groupBox = QtWidgets.QGroupBox("Controls")
        form = QtWidgets.QFormLayout(self.ctl_groupBox)

        self.ikGlobal_checkBox = QtWidgets.QCheckBox(
            "IK Control Under The Global Control")
        self.ikGlobal_checkBox.setChecked(True)
        self.ikGlobal_checkBox.setToolTip(
            "The component usually rides a turntable that turns towards the "
            "IK control. The control cannot live under it then, or it would "
            "turn itself. Off, it stays under the component root.")
        form.addRow(self.ikGlobal_checkBox)

        self.yawPivot_checkBox = QtWidgets.QCheckBox(
            "IK Control Turns Around The Turntable")
        self.yawPivot_checkBox.setChecked(True)
        self.yawPivot_checkBox.setToolTip(
            "Opens ry on the IK control and puts its pivot on the vertical "
            "through the root pin: turning the control swings it round the "
            "machine, and a turntable that aims at it turns with it.")
        form.addRow(self.yawPivot_checkBox)

        self.ctlSize_spinBox = _double_spin(0.01, 100.0, 1.0)
        form.addRow("Control Size", self.ctlSize_spinBox)

        main_layout.addWidget(self.ctl_groupBox)

        main_layout.addStretch(1)
