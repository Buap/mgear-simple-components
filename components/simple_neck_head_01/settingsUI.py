"""Settings UI for the simple_neck_head_01 component.

Hand written (no .ui compilation needed).
"""

from mgear.vendor.Qt import QtWidgets


def _double_spin(minimum, maximum, value, step=0.5, decimals=2):
    box = QtWidgets.QDoubleSpinBox()
    box.setDecimals(decimals)
    box.setMinimum(minimum)
    box.setMaximum(maximum)
    box.setSingleStep(step)
    box.setValue(value)
    return box


class Ui_Form(object):

    def setupUi(self, Form):
        Form.setObjectName("simple_neck_head_01_settings")
        Form.resize(400, 360)

        main_layout = QtWidgets.QVBoxLayout(Form)

        # ------------------------------------------------ neck
        self.neck_groupBox = QtWidgets.QGroupBox("Neck")
        form = QtWidgets.QFormLayout(self.neck_groupBox)

        self.division_spinBox = QtWidgets.QSpinBox()
        self.division_spinBox.setMinimum(1)
        self.division_spinBox.setMaximum(32)
        self.division_spinBox.setValue(3)
        self.division_spinBox.setToolTip(
            "Number of neck joints, spread evenly from the guide root to "
            "the head. The source rig has 3.")
        form.addRow("Neck Joints", self.division_spinBox)

        self.ctlSize_spinBox = _double_spin(0.01, 100.0, 1.0, 0.1)
        form.addRow("Control Size", self.ctlSize_spinBox)

        self.asCompatible_checkBox = QtWidgets.QCheckBox(
            "Advanced Skeleton Compatible")
        self.asCompatible_checkBox.setToolTip(
            "On: the neck shares its turn exactly the way the Advanced "
            "Skeleton rig does, rotate order quirk included, so animation "
            "from it plays the same.\n"
            "Off: exact shares, the head always takes the whole turn of the "
            "neck control.")
        form.addRow(self.asCompatible_checkBox)

        main_layout.addWidget(self.neck_groupBox)

        # ------------------------------------------------ defaults
        self.defaults_groupBox = QtWidgets.QGroupBox("Channel Defaults")
        form = QtWidgets.QFormLayout(self.defaults_groupBox)

        self.biasDefault_spinBox = _double_spin(-10.0, 10.0, 0.0)
        self.biasDefault_spinBox.setToolTip(
            "Neck control 'bias': -10 leaves the base joint still and turns "
            "the rest, 10 turns the base joint alone, 0 shares evenly.")
        form.addRow("Bias", self.biasDefault_spinBox)

        self.globalDefault_spinBox = _double_spin(0.0, 10.0, 0.0)
        self.globalDefault_spinBox.setToolTip(
            "Head control 'Global': 0 the head follows the neck, 10 it "
            "keeps its orientation in world space.")
        form.addRow("Global", self.globalDefault_spinBox)

        main_layout.addWidget(self.defaults_groupBox)
        main_layout.addStretch()
