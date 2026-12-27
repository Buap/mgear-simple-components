"""Settings UI for the simple_wing_01 component.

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


def _int_spin(minimum, maximum, value):
    box = QtWidgets.QSpinBox()
    box.setMinimum(minimum)
    box.setMaximum(maximum)
    box.setSingleStep(1)
    box.setValue(value)
    return box


class Ui_Form(object):

    def setupUi(self, Form):
        Form.setObjectName("simple_wing_01_settings")
        Form.resize(400, 540)

        main_layout = QtWidgets.QVBoxLayout(Form)

        # ------------------------------------------------ feather counts
        self.feathers_groupBox = QtWidgets.QGroupBox("Feathers")
        form = QtWidgets.QFormLayout(self.feathers_groupBox)

        self.feathers_label = QtWidgets.QLabel(
            "How many feathers each section gets. One guide locator is drawn "
            "per feather: changing a count here adds or removes them right "
            "away, and any locator that was already placed by hand stays "
            "where it is.")
        self.feathers_label.setWordWrap(True)
        form.addRow(self.feathers_label)

        grid = QtWidgets.QGridLayout()
        grid.addWidget(QtWidgets.QLabel("<b>Feathers</b>"), 0, 1)
        grid.addWidget(QtWidgets.QLabel("<b>Bones each</b>"), 0, 2)

        self.scapulaFeathers_spinBox = _int_spin(0, 100, 5)
        self.scapulaFeathers_spinBox.setToolTip(
            "Feathers between the shoulder and the elbow.")
        self.scapulaSegments_spinBox = _int_spin(1, 20, 3)
        self.scapulaSegments_spinBox.setToolTip(
            "Bones inside one scapula feather.")

        self.secondaryFeathers_spinBox = _int_spin(0, 100, 5)
        self.secondaryFeathers_spinBox.setToolTip(
            "Feathers between the elbow and the wrist.")
        self.secondarySegments_spinBox = _int_spin(1, 20, 3)
        self.secondarySegments_spinBox.setToolTip(
            "Bones inside one secondary feather.")

        self.primaryFeathers_spinBox = _int_spin(0, 100, 5)
        self.primaryFeathers_spinBox.setToolTip(
            "Feathers between the wrist and the hand.")
        self.primarySegments_spinBox = _int_spin(1, 20, 3)
        self.primarySegments_spinBox.setToolTip(
            "Bones inside one primary feather. The long flight feathers are "
            "the ones that usually need more.")

        rows = (("Scapula (shoulder - elbow)",
                 self.scapulaFeathers_spinBox, self.scapulaSegments_spinBox),
                ("Secondary (elbow - wrist)",
                 self.secondaryFeathers_spinBox,
                 self.secondarySegments_spinBox),
                ("Primary (wrist - hand)",
                 self.primaryFeathers_spinBox, self.primarySegments_spinBox))

        for row, (text, count, seg) in enumerate(rows):
            grid.addWidget(QtWidgets.QLabel(text), row + 1, 0)
            grid.addWidget(count, row + 1, 1)
            grid.addWidget(seg, row + 1, 2)

        form.addRow(grid)

        self.segments_label = QtWidgets.QLabel(
            "A feather with one bone is a single joint, as before. With more "
            "it becomes a chain: every bone gets its own small FK control, "
            "and the Bend / Sweep / Twist channels of the aim controls curl "
            "the whole chain.")
        self.segments_label.setWordWrap(True)
        form.addRow(self.segments_label)

        self.segmentCtls_checkBox = QtWidgets.QCheckBox(
            "Show the per bone controls")
        self.segmentCtls_checkBox.setToolTip(
            "Off builds the feather chains without their small FK controls, "
            "so only the base control and the aim channels drive them.")
        form.addRow(self.segmentCtls_checkBox)

        self.locators_label = QtWidgets.QLabel(
            "A feather locator sets the base of the feather with its "
            "position, the direction the feather points at with its +Y axis "
            "and the roll around that direction with its +X axis. How far "
            "along the section it sits also sets how much the feather "
            "listens to each of the two aim controls.")
        self.locators_label.setWordWrap(True)
        form.addRow(self.locators_label)

        buttons = QtWidgets.QHBoxLayout()

        self.distribute_pushButton = QtWidgets.QPushButton(
            "Distribute Feathers")
        self.distribute_pushButton.setToolTip(
            "Put every feather locator back on the default layout: evenly "
            "spread between the two stations of its section, pointing at "
            "the interpolation of the two aim locators.\n"
            "This overwrites the ones placed by hand.")
        buttons.addWidget(self.distribute_pushButton)

        self.select_pushButton = QtWidgets.QPushButton(
            "Select Feather Locators")
        self.select_pushButton.setToolTip(
            "Select every feather locator of this wing.")
        buttons.addWidget(self.select_pushButton)

        form.addRow(buttons)

        main_layout.addWidget(self.feathers_groupBox)

        # ------------------------------------------------ feather behaviour
        self.featherBehaviour_groupBox = QtWidgets.QGroupBox(
            "Feather Behaviour")
        f_form = QtWidgets.QFormLayout(self.featherBehaviour_groupBox)

        self.featherFollow_spinBox = _double_spin(0.0, 1.0, 1.0, 0.05)
        self.featherFollow_spinBox.setToolTip(
            "How much the base of a feather slides along its section when "
            "the wing bends or stretches.\n"
            "1 = the feathers stay spread between the two stations of the "
            "section, 0 = they are rigid to the station of their own "
            "section, like the reference rig.")
        f_form.addRow("Follow The Section", self.featherFollow_spinBox)

        self.featherCtlSize_spinBox = _double_spin(0.01, 100.0, 1.0, 0.1)
        self.featherCtlSize_spinBox.setToolTip(
            "Size of the feather and aim control icons. 1 draws a feather "
            "the length of the aim locator of its station.")
        f_form.addRow("Feather Control Size", self.featherCtlSize_spinBox)

        self.autoOrient_spinBox = _double_spin(0.0, 1.0, 1.0, 0.05)
        self.autoOrient_spinBox.setToolTip(
            "Default value of the Auto Orient channel: how much the elbow "
            "aim control averages the two aim controls around it, so the fan "
            "stays smooth across the elbow.")
        f_form.addRow("Auto Orient Aim B", self.autoOrient_spinBox)

        main_layout.addWidget(self.featherBehaviour_groupBox)

        # ------------------------------------------------ chain
        self.chain_groupBox = QtWidgets.QGroupBox("Chain")
        c_form = QtWidgets.QFormLayout(self.chain_groupBox)

        self.blend_spinBox = _double_spin(0.0, 1.0, 1.0, 0.05)
        self.blend_spinBox.setToolTip(
            "Default value of the Fk/Ik Blend channel. 0 = FK, 1 = IK, the "
            "same way round as the standard mGear limbs.")
        c_form.addRow("Default Fk/Ik Blend", self.blend_spinBox)

        self.maxstretch_spinBox = _double_spin(1.0, 99.0, 1.5, 0.1)
        self.maxstretch_spinBox.setToolTip(
            "Default value of the Max Stretch channel of the IK chain.")
        c_form.addRow("Max Stretch", self.maxstretch_spinBox)

        self.ctlSize_spinBox = _double_spin(0.01, 100.0, 1.0, 0.1)
        self.ctlSize_spinBox.setToolTip(
            "Size of the chain control icons.")
        c_form.addRow("Control Size", self.ctlSize_spinBox)

        main_layout.addWidget(self.chain_groupBox)

        main_layout.addItem(
            QtWidgets.QSpacerItem(
                20, 40,
                QtWidgets.QSizePolicy.Minimum,
                QtWidgets.QSizePolicy.Expanding))

        QtCore.QMetaObject.connectSlotsByName(Form)
