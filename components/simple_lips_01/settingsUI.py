"""Settings UI for the simple_lips_01 component.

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
        Form.setObjectName("simple_lips_01_settings")
        Form.resize(400, 580)

        main_layout = QtWidgets.QVBoxLayout(Form)

        # ------------------------------------------------ mouth reference
        self.mouthRef_groupBox = QtWidgets.QGroupBox("Mouth Module Reference")
        ref_layout = QtWidgets.QVBoxLayout(self.mouthRef_groupBox)

        self.mouthRef_label = QtWidgets.QLabel(
            "Guide root of the mouth_01 / mouth_02 component driving the "
            "lips and the jaw")
        self.mouthRef_label.setWordWrap(True)
        ref_layout.addWidget(self.mouthRef_label)

        self.mouthRef_lineEdit = QtWidgets.QLineEdit()
        self.mouthRef_lineEdit.setReadOnly(True)
        ref_layout.addWidget(self.mouthRef_lineEdit)

        btn_layout = QtWidgets.QHBoxLayout()
        self.mouthRef_pushButton = QtWidgets.QPushButton("Set From Selection")
        self.mouthRefClear_pushButton = QtWidgets.QPushButton("Clear")
        btn_layout.addWidget(self.mouthRef_pushButton)
        btn_layout.addWidget(self.mouthRefClear_pushButton)
        ref_layout.addLayout(btn_layout)

        main_layout.addWidget(self.mouthRef_groupBox)

        # ------------------------------------------------ symmetry
        self.symmetry_groupBox = QtWidgets.QGroupBox("Guide Symmetry")
        sym_layout = QtWidgets.QVBoxLayout(self.symmetry_groupBox)

        self.symmetry_label = QtWidgets.QLabel(
            "Place the locators of one side only, then copy them across to "
            "the other side. The mirror plane is the YZ plane of the guide "
            "root; the center locators, 'upper' and 'lower', are left "
            "untouched.")
        self.symmetry_label.setWordWrap(True)
        sym_layout.addWidget(self.symmetry_label)

        sym_btn_layout = QtWidgets.QHBoxLayout()
        self.mirrorLtoR_pushButton = QtWidgets.QPushButton(
            u"Mirror Left → Right")
        self.mirrorLtoR_pushButton.setToolTip(
            "Copy upperL, cornerL and lowerL onto upperR, cornerR and "
            "lowerR, mirrored.")
        self.mirrorRtoL_pushButton = QtWidgets.QPushButton(
            u"Mirror Right → Left")
        self.mirrorRtoL_pushButton.setToolTip(
            "Copy upperR, cornerR and lowerR onto upperL, cornerL and "
            "lowerL, mirrored.")
        sym_btn_layout.addWidget(self.mirrorLtoR_pushButton)
        sym_btn_layout.addWidget(self.mirrorRtoL_pushButton)
        sym_layout.addLayout(sym_btn_layout)

        main_layout.addWidget(self.symmetry_groupBox)

        # ------------------------------------------------ behaviour
        self.behaviour_groupBox = QtWidgets.QGroupBox("Behaviour")
        form = QtWidgets.QFormLayout(self.behaviour_groupBox)

        self.cornerBias_spinBox = _double_spin(0.0, 1.0, 0.5)
        self.cornerBias_spinBox.setToolTip(
            "How much the in between controls listen to the corner instead "
            "of the upper / lower lip control.\n"
            "0 = only the upper / lower control, 1 = only the corner, "
            "0.5 = half and half.")
        form.addRow("Corner Bias", self.cornerBias_spinBox)

        self.ctlSize_spinBox = _double_spin(0.01, 100.0, 1.0, 0.1)
        form.addRow("Control Size", self.ctlSize_spinBox)

        self.moveSideTravel_spinBox = _double_spin(0.0, 10.0, 1.0, 0.1)
        self.moveSideTravel_spinBox.setToolTip(
            "How far the lips slide sideways for a given move control "
            "move.\n"
            "1 = the lips track the control, 0.5 = half as far, 2 = twice "
            "as far.\n"
            "The swing angle is worked out from this and from the distance "
            "to the rotation center, so it stays right wherever that "
            "center is.")
        form.addRow("Move Side Travel", self.moveSideTravel_spinBox)

        self.moveUpTravel_spinBox = _double_spin(0.0, 10.0, 1.0, 0.1)
        self.moveUpTravel_spinBox.setToolTip(
            "How far the lips ride up and down for a given move control "
            "move.\n"
            "1 = the lips track the control.")
        form.addRow("Move Up Travel", self.moveUpTravel_spinBox)

        self.moveMaxAngle_spinBox = _double_spin(0.0, 89.0, 80.0, 1.0, 1)
        self.moveMaxAngle_spinBox.setToolTip(
            "Furthest the lips are allowed to swing around the rotation "
            "center, in degrees, at full move control deflection.\n"
            "Lower it to keep the mouth from turning too far. If the side "
            "travel would need more than this, the angle wins and the lips "
            "travel less.")
        form.addRow("Move Max Angle", self.moveMaxAngle_spinBox)

        self.moveCornerLag_spinBox = _double_spin(0.0, 1.0, 0.5)
        self.moveCornerLag_spinBox.setToolTip(
            "How much of the swing the mouth corners keep.\n"
            "1 = the whole mouth slides as one rigid piece, the rim keeps "
            "its shape exactly.\n"
            "0.5 = the corners travel half as far, so the rim stretches "
            "into the move.\n"
            "Lowering it too far would pile the lip centers onto the "
            "leading corner, so the component raises it as needed to keep "
            "the rim readable, and says so in the build log.")
        form.addRow("Move Corner Lag", self.moveCornerLag_spinBox)

        self.moveArcRadius_spinBox = _double_spin(0.0, 100.0, 0.0, 0.1)
        self.moveArcRadius_spinBox.setToolTip(
            "Distance from the lips to the center they swing around, in "
            "mouth half widths.\n"
            "0 = sit exactly on the mouth reference 'rotcenter'.\n"
            "That locator is the jaw hinge though, which is far closer than "
            "the curve the lips really slide on, so a small value there "
            "forces a huge swing and the rim wraps around the center. Push "
            "it out to flatten the arc: 2.0 reaches a 1:1 side travel at a "
            "30 degree swing, 2.9 at 20 degrees.")
        form.addRow("Move Arc Radius", self.moveArcRadius_spinBox)

        self.moveCtlDistance_spinBox = _double_spin(0.0, 100.0, 0.6, 0.1)
        self.moveCtlDistance_spinBox.setToolTip(
            "How far in front of the module center the move control floats, "
            "in mouth half widths.\n"
            "It is measured along the forward axis of the guide root, so 0 "
            "puts the control on the mouth center. Raise it to keep the "
            "control clear of a rim that curves forward, or of the face "
            "geometry.")
        form.addRow("Move Control Distance", self.moveCtlDistance_spinBox)

        self.useLocatorOrientation_checkBox = QtWidgets.QCheckBox(
            "Use Locator Orientation")
        self.useLocatorOrientation_checkBox.setToolTip(
            "Off: every control uses the mouth frame, built from the locator "
            "positions.\n"
            "On: every control takes the full rotation of its own guide "
            "locator, for a curved mouth.")
        form.addRow("", self.useLocatorOrientation_checkBox)

        main_layout.addWidget(self.behaviour_groupBox)

        # ------------------------------------------------ follow
        self.follow_groupBox = QtWidgets.QGroupBox(
            "Mouth Module Follow (default values)")
        follow_form = QtWidgets.QFormLayout(self.follow_groupBox)

        self.upperFollow_spinBox = _double_spin(0.0, 1.0, 1.0)
        self.upperFollow_spinBox.setToolTip(
            "How much the upper lip section follows the mouth module upper "
            "lip control.")
        follow_form.addRow("Upper Lip", self.upperFollow_spinBox)

        self.lowerFollow_spinBox = _double_spin(0.0, 1.0, 1.0)
        self.lowerFollow_spinBox.setToolTip(
            "How much the lower lip section follows the mouth module lower "
            "lip control.")
        follow_form.addRow("Lower Lip", self.lowerFollow_spinBox)

        self.cornerFollow_spinBox = _double_spin(0.0, 1.0, 0.5)
        self.cornerFollow_spinBox.setToolTip(
            "Corners follow the jaw.\n"
            "0 = the corners stay with the upper lip and do not drop when "
            "the jaw opens.\n"
            "1 = the corners ride the lower lip all the way down.")
        follow_form.addRow("Corners Follow Jaw", self.cornerFollow_spinBox)

        main_layout.addWidget(self.follow_groupBox)

        main_layout.addItem(
            QtWidgets.QSpacerItem(
                20, 40,
                QtWidgets.QSizePolicy.Minimum,
                QtWidgets.QSizePolicy.Expanding))

        QtCore.QMetaObject.connectSlotsByName(Form)
