"""Settings UI for the simple_wheel_01 component.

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
        Form.setObjectName("simple_wheel_01_settings")
        Form.resize(400, 400)

        main_layout = QtWidgets.QVBoxLayout(Form)

        # ------------------------------------------------ the wheel
        self.wheel_groupBox = QtWidgets.QGroupBox("Wheel")
        form = QtWidgets.QFormLayout(self.wheel_groupBox)

        self.radius_label = QtWidgets.QLabel(
            "The radius is the distance from the root locator to the bottom "
            "one, so the wheel is resized by moving them.")
        self.radius_label.setWordWrap(True)
        form.addRow(self.radius_label)

        self.autoRoll_spinBox = _double_spin(0.0, 1.0, 1.0)
        self.autoRoll_spinBox.setToolTip(
            "Starting value of the Auto Roll channel. 1 rolls the wheel from "
            "the ground it covers, 0 leaves it to the manual spin.")
        form.addRow("Auto Roll", self.autoRoll_spinBox)

        main_layout.addWidget(self.wheel_groupBox)

        # ------------------------------------------------ controls
        self.ctl_groupBox = QtWidgets.QGroupBox("Controls")
        form = QtWidgets.QFormLayout(self.ctl_groupBox)

        self.ctl_label = QtWidgets.QLabel(
            "The wheel is placed by the control on its contact point; the "
            "hub control rides a radius above it. Neither of them turns the "
            "wheel on its own axle: that is what Manual Spin and the roll "
            "are for, so their `rx` is locked.")
        self.ctl_label.setWordWrap(True)
        form.addRow(self.ctl_label)

        self.tweakCtls_checkBox = QtWidgets.QCheckBox(
            "Build The Tweak Controls")
        self.tweakCtls_checkBox.setChecked(True)
        self.tweakCtls_checkBox.setToolTip(
            "A small control on top of each of the two main ones, hidden "
            "until the Tweak Controls channel is turned on.")
        form.addRow(self.tweakCtls_checkBox)

        self.ctlSize_spinBox = _double_spin(0.01, 100.0, 1.0)
        form.addRow("Control Size", self.ctlSize_spinBox)

        main_layout.addWidget(self.ctl_groupBox)

        # ------------------------------------------------ note
        self.note_label = QtWidgets.QLabel(
            "<b>Animation channels</b> (on the UI host): Steer, Manual Spin, "
            "Auto Roll, Brake and Reset Roll.<br><br>"
            "The roll adds up frame by frame, so scrubbing backwards adds to "
            "it as well. Reset Roll wipes the total and holds it at zero "
            "while it is on.")
        self.note_label.setWordWrap(True)
        main_layout.addWidget(self.note_label)

        main_layout.addStretch(1)
