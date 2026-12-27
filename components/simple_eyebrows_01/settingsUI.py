"""Settings UI for the simple_eyebrows_01 component.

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
        Form.setObjectName("simple_eyebrows_01_settings")
        Form.resize(400, 520)

        main_layout = QtWidgets.QVBoxLayout(Form)

        # ------------------------------------------------ symmetry
        self.symmetry_groupBox = QtWidgets.QGroupBox("Guide Symmetry")
        sym_layout = QtWidgets.QVBoxLayout(self.symmetry_groupBox)

        self.symmetry_label = QtWidgets.QLabel(
            "Place the locators of one brow only, then copy them across to "
            "the other side. The mirror plane is the YZ plane of the guide "
            "root.")
        self.symmetry_label.setWordWrap(True)
        sym_layout.addWidget(self.symmetry_label)

        sym_btn_layout = QtWidgets.QHBoxLayout()
        self.mirrorLtoR_pushButton = QtWidgets.QPushButton(
            u"Mirror Left → Right")
        self.mirrorLtoR_pushButton.setToolTip(
            "Copy the left brow locators onto the right brow, mirrored.")
        self.mirrorRtoL_pushButton = QtWidgets.QPushButton(
            u"Mirror Right → Left")
        self.mirrorRtoL_pushButton.setToolTip(
            "Copy the right brow locators onto the left brow, mirrored.")
        sym_btn_layout.addWidget(self.mirrorLtoR_pushButton)
        sym_btn_layout.addWidget(self.mirrorRtoL_pushButton)
        sym_layout.addLayout(sym_btn_layout)

        main_layout.addWidget(self.symmetry_groupBox)

        # ------------------------------------------------ behaviour
        self.behaviour_groupBox = QtWidgets.QGroupBox("Behaviour")
        form = QtWidgets.QFormLayout(self.behaviour_groupBox)

        self.shiftBias_spinBox = _double_spin(0.0, 1.0, 0.5)
        self.shiftBias_spinBox.setToolTip(
            "How much a shift control listens to the mid control instead of "
            "the inner / outer control next to it.\n"
            "0 = only the end control, 1 = only the mid control, "
            "0.5 = half and half, like the source rig.")
        form.addRow("Shift Bias", self.shiftBias_spinBox)

        self.midSlide_checkBox = QtWidgets.QCheckBox("Mid Slides With Ends")
        self.midSlide_checkBox.setToolTip(
            "On: the mid control slides with the average of the inner and "
            "outer controls, so the brow keeps its shape when the ends are "
            "pulled. Sideways it follows them fully, in height by the "
            "amount below. Depth stays with the animator.")
        form.addRow("", self.midSlide_checkBox)

        self.midSlideY_spinBox = _double_spin(0.0, 1.0, 1.0)
        self.midSlideY_spinBox.setToolTip(
            "How much of the up / down move of the inner and outer controls "
            "the mid control follows.\n"
            "0 = the height is left to the animator, 1 = the mid point rides "
            "the ends as tightly as it does sideways.")
        form.addRow("Mid Slide Y Amount", self.midSlideY_spinBox)

        self.ctlSize_spinBox = _double_spin(0.01, 100.0, 1.0, 0.1)
        form.addRow("Control Size", self.ctlSize_spinBox)

        self.useLocatorOrientation_checkBox = QtWidgets.QCheckBox(
            "Use Locator Orientation")
        self.useLocatorOrientation_checkBox.setToolTip(
            "Off: every control uses the module frame taken from the guide "
            "root.\n"
            "On: every control takes the full rotation of its own guide "
            "locator, so an arched brow keeps its controls tangent to the "
            "arch and translate Z pushes them straight out of the face.")
        form.addRow("", self.useLocatorOrientation_checkBox)

        main_layout.addWidget(self.behaviour_groupBox)

        main_layout.addItem(
            QtWidgets.QSpacerItem(
                20, 40,
                QtWidgets.QSizePolicy.Minimum,
                QtWidgets.QSizePolicy.Expanding))

        QtCore.QMetaObject.connectSlotsByName(Form)
