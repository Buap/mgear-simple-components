"""Settings UI for the simple_ribbon_01 component.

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


def _int_spin(minimum, maximum, value):
    box = QtWidgets.QSpinBox()
    box.setMinimum(minimum)
    box.setMaximum(maximum)
    box.setSingleStep(1)
    box.setValue(value)
    return box


class Ui_Form(object):

    def setupUi(self, Form):
        Form.setObjectName("simple_ribbon_01_settings")
        Form.resize(400, 520)

        main_layout = QtWidgets.QVBoxLayout(Form)

        # ------------------------------------------------ layout
        self.ribbon_groupBox = QtWidgets.QGroupBox("Ribbon")
        form = QtWidgets.QFormLayout(self.ribbon_groupBox)

        self.ribbon_label = QtWidgets.QLabel(
            "How the ribbon is made. The driven joints are the ones that ride "
            "the surface and get skinned; the mid controls bend it between "
            "the root and the tip.")
        self.ribbon_label.setWordWrap(True)
        form.addRow(self.ribbon_label)

        self.driven_spinBox = _int_spin(1, 100, 5)
        self.driven_spinBox.setToolTip(
            "Joints riding the surface, spread evenly along it.")
        form.addRow("Driven Joints", self.driven_spinBox)

        self.midCtls_spinBox = _int_spin(0, 20, 1)
        self.midCtls_spinBox.setToolTip(
            "Controls between the root and the tip. Each one gets a driver "
            "joint that skins the surface, and a bezier anchor of its own.")
        form.addRow("Mid Controls", self.midCtls_spinBox)

        self.surfaceSpans_spinBox = _int_spin(0, 50, 5)
        self.surfaceSpans_spinBox.setToolTip(
            "Spans of the nurbs surface along its length. 0 uses one span "
            "per driver control, which is the least the skin needs.")
        form.addRow("Surface Spans", self.surfaceSpans_spinBox)

        self.ribbonWidth_spinBox = _double_spin(0.001, 100.0, 0.2)
        self.ribbonWidth_spinBox.setToolTip(
            "Width of the surface, in guide size units. It also sets how big "
            "the controls are drawn.")
        form.addRow("Width", self.ribbonWidth_spinBox)

        main_layout.addWidget(self.ribbon_groupBox)

        # ------------------------------------------------ bezier
        self.bezier_groupBox = QtWidgets.QGroupBox("Bezier Layer")
        form = QtWidgets.QFormLayout(self.bezier_groupBox)

        self.bezier_label = QtWidgets.QLabel(
            "A bezier curve on top of the ribbon, with an anchor on every "
            "driver control and a tangent handle on either side of it. It "
            "bends the surface before the skin reads it, so the bend follows "
            "the ribbon wherever the drivers take it.")
        self.bezier_label.setWordWrap(True)
        form.addRow(self.bezier_label)

        self.bezier_checkBox = QtWidgets.QCheckBox("Build The Bezier Layer")
        self.bezier_checkBox.setChecked(True)
        form.addRow(self.bezier_checkBox)

        self.bezierCtlOffset_spinBox = _double_spin(0.0, 100.0, 3.0)
        self.bezierCtlOffset_spinBox.setToolTip(
            "How far off the ribbon the bezier controls are drawn, in "
            "ribbon widths, so they do not sit inside the surface.")
        form.addRow("Control Offset", self.bezierCtlOffset_spinBox)

        main_layout.addWidget(self.bezier_groupBox)

        # ------------------------------------------------ volume
        self.volume_groupBox = QtWidgets.QGroupBox("Volume")
        form = QtWidgets.QFormLayout(self.volume_groupBox)

        self.volume_label = QtWidgets.QLabel(
            "Starting values of the animation channels. Auto Volume squashes "
            "the joints from the length of the surface, Manual Volume by "
            "hand, and Gradual Volume takes the squash off the ends of the "
            "ribbon and puts it in the middle.")
        self.volume_label.setWordWrap(True)
        form.addRow(self.volume_label)

        self.autoVolume_spinBox = _double_spin(0.0, 1.0, 1.0)
        form.addRow("Auto Volume", self.autoVolume_spinBox)

        self.manualVolume_spinBox = _double_spin(-1.0, 5.0, 0.0)
        form.addRow("Manual Volume", self.manualVolume_spinBox)

        self.gradualVolume_spinBox = _double_spin(0.0, 1.0, 0.0)
        form.addRow("Gradual Volume", self.gradualVolume_spinBox)

        self.gradualIntensity_spinBox = _double_spin(-10.0, 10.0, 0.0, 0.5)
        self.gradualIntensity_spinBox.setToolTip(
            "How deep the middle of the ribbon squashes.")
        form.addRow("Gradual Intensity", self.gradualIntensity_spinBox)

        self.gradualSpread_spinBox = _double_spin(-10.0, 10.0, 0.0, 0.5)
        self.gradualSpread_spinBox.setToolTip(
            "Where along the falloff the deepest point sits.")
        form.addRow("Gradual Spread", self.gradualSpread_spinBox)

        main_layout.addWidget(self.volume_groupBox)

        # ------------------------------------------------ controls
        self.ctl_groupBox = QtWidgets.QGroupBox("Controls")
        form = QtWidgets.QFormLayout(self.ctl_groupBox)

        self.ctlSize_spinBox = _double_spin(0.01, 100.0, 1.0)
        form.addRow("Control Size", self.ctlSize_spinBox)

        main_layout.addWidget(self.ctl_groupBox)

        main_layout.addStretch(1)
