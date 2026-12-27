"""simpleHingeIk - an IK solver for chains of single axis joints.

The joints of a robot arm are hinges: each one turns around one axis and
nothing else. Maya's own solvers either miss the goal on such a chain
(ikRPsolver, ikSCsolver: they solve as if the joints were free and then drop
the locked axes) or reach it by walking from wherever the chain was on the
frame before (ikMCsolver), so the same goal gives a different pose depending
on how it was approached.

This node solves the chain numerically, and always starts from the pose it is
handed - the `seed` angles: the answer depends on the goal and the seed
alone, so a frame evaluates the same whether it is played, scrubbed or
rendered on its own.

The chain
---------
Everything is given in the space of the chain base::

    rest[i]    the local matrix of hinge `i` under hinge `i - 1`, at zero
    axis[i]    which of its own axes hinge `i` turns around
    seed[i]    the angle hinge `i` starts the solve from
    tip        the local matrix of the chain end under the last hinge
    goal       where the end has to be
    pole       the point the elbow leans towards
    limited[i], lower[i], upper[i]
               the angles hinge `i` may not leave, when it has a limit

so the frame of a hinge is `rot(axis[i], angle[i]) * rest[i] * frame[i - 1]`.

The solve
---------
Levenberg-Marquardt on the position of the end: a damped least squares step
is only taken when it brings the end closer, and the damping is raised until
one does. The distance to the goal can only go down, so a goal out of reach
settles on the nearest pose the chain has instead of thrashing about.

A chain with more hinges than the three a position needs has room to spare:
the end can stay on the goal while the elbow swings around. With `usePole`
on, that room is used to turn the arm until the plane the `elbow` hinge
folds in goes through the `pole` point - a pole vector. Without it what
fills the room is the seed: the solve moves as little as it can from where
it started.

A hinge that cannot move the end at all - a roll along the forearm - is left
exactly on its seed either way.

A hinge with a limit is taken out of a step that would push it further into
it, so the others make up for what it cannot give. That is what keeps an
elbow from folding backwards.

An arm stretched out straight is the one pose a solve cannot start from: no
turn of any hinge brings the end closer to the base, so there is nothing to
tell it which way to fold. With `useBend` on, the elbow starts every solve
at the `bend` angle instead - the preferred angle of a Maya IK chain. A seed
that already has the end on the goal is still returned as it is, so the
build pose stays the build pose.

The outputs
-----------
`outAngle` is the solved angle of every hinge. `outOffset` is what has to be
added to the seed to get there, times `blend`: put it on a transform above a
control that carries the seed and the two add up to the blend of both.
"""

import math

import maya.api.OpenMaya as om


def maya_useNewAPI():
    """Tell Maya this plug-in uses the Python API 2.0."""
    pass


NODE_NAME = "simpleHingeIk"
# from the range Autodesk leaves for plug-ins that stay in house
NODE_ID = om.MTypeId(0x0007F7A1)

# How far the end is allowed to travel in one iteration, in chain lengths.
# The steps are linear and the chain is not, so a goal far from the seed is
# walked to rather than jumped at.
MAX_STEP = 0.2
# What the damping is multiplied by when a step fails to bring the end
# closer, and what it is divided by again when one does.
DAMPING_UP = 8.0
DAMPING_DOWN = 2.0
# How many times in a row the damping is raised before the solve takes the
# pose it has for the nearest there is. A goal out of reach ends every solve
# this way, so it must not take long.
DAMPING_RAISES = 5
# A step smaller than this, in radians, is the solve standing still.
STALL = 1e-7
# The pole vector works in what the end leaves free, and finding that takes
# an inverse of its own. This one is damped far less than the solve is: any
# damping lets a little of the end leak into what is called free.
PROJECTION = 1e-4
# How far the pole vector turns the arm in one go, in radians, and how
# close to the pole counts as turned to it.
MAX_SWIVEL = 0.35
POLE_TOLERANCE = 1e-4


##########################################################
# THE MATHS
##########################################################


def rotation(axis, angle):
    """Matrix of a turn of `angle` radians around the local axis `axis`."""

    c = math.cos(angle)
    s = math.sin(angle)

    if axis == 0:
        return om.MMatrix((1, 0, 0, 0, 0, c, s, 0, 0, -s, c, 0, 0, 0, 0, 1))
    if axis == 1:
        return om.MMatrix((c, 0, -s, 0, 0, 1, 0, 0, s, 0, c, 0, 0, 0, 0, 1))
    return om.MMatrix((c, s, 0, 0, -s, c, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1))


def forward(rest, axes, tip, angles):
    """The frame of every hinge and of the chain end, for these angles."""

    frames = []
    frame = om.MMatrix()
    for local, axis, angle in zip(rest, axes, angles):
        frame = rotation(axis, angle) * local * frame
        frames.append(frame)

    return frames, tip * frame


def _row(m, i):
    return om.MVector(m[i * 4], m[i * 4 + 1], m[i * 4 + 2])


def _damped_inverse(columns, damping2):
    """Inverse of `J Jt + damping2 I`, the 3 by 3 heart of the solve."""

    xx = xy = xz = yy = yz = zz = 0.0
    for c in columns:
        xx += c.x * c.x
        xy += c.x * c.y
        xz += c.x * c.z
        yy += c.y * c.y
        yz += c.y * c.z
        zz += c.z * c.z

    return om.MMatrix((xx + damping2, xy, xz, 0,
                       xy, yy + damping2, yz, 0,
                       xz, yz, zz + damping2, 0,
                       0, 0, 0, 1)).inverse()


def solve(rest, axes, tip, goal, seed=None, iterations=200,
          tolerance=1e-4, damping=0.01, pole=None, elbow=-1, limits=None,
          bend=None):
    """Angles that put the end of the chain on the goal.

    Arguments:
        rest (list of MMatrix): local matrix of every hinge at zero.
        axes (list of int): 0, 1 or 2, the axis every hinge turns around.
        tip (MMatrix): local matrix of the chain end under the last hinge.
        goal (MMatrix): where the end has to be, in the space of the base.
        seed (list of float): the angles the solve starts from, in radians.
            The rest pose when left out.
        iterations (int): the most poses one solve may try.
        tolerance (float): how close to the goal counts as there.
        damping (float): in chain lengths, the least the solve is damped by.
        pole (MVector): the point the elbow leans towards, in the space of
            the base. No pole vector when left out.
        elbow (int): the hinge that is the elbow.
        limits (list): per hinge, the (lowest, highest) angle it may take in
            radians, or None for a hinge that turns all the way round.
        bend (float): the angle the elbow starts the solve from, whatever
            the seed has it on. Left out, the elbow starts from the seed.

    Returns:
        (list of float, float): the angles in radians, and how far the end
        is left from the goal.
    """

    count = len(rest)
    limits = list(limits or []) + [None] * count

    def clamp(values):
        return [v if limit is None else min(max(v, limit[0]), limit[1])
                for v, limit in zip(values, limits)]

    angles = [0.0] * count
    if seed:
        for i, angle in enumerate(seed[:count]):
            angles[i] = angle
    angles = clamp(angles)
    if not count:
        return angles, 0.0

    reach = sum(_row(m, 3).length() for m in rest[1:]) + _row(tip, 3).length()
    reach = max(reach, 1e-6)

    floor = (damping * reach) ** 2
    max_step = MAX_STEP * reach
    target = _row(goal, 3)

    # one list so the two stages below share the budget
    tries = [0]

    def pose(values):
        tries[0] += 1
        frames, end = forward(rest, axes, tip, values)
        position = _row(end, 3)
        return frames, position, (target - position).length()

    def columns_of(frames, position):
        """What a turn of every hinge does to the end."""
        return [_row(frame, axis) ^ (position - _row(frame, 3))
                for frame, axis in zip(frames, axes)]

    def stopped(angles, step, held):
        """The hinges this step pushes further into a limit they are on."""
        found = []
        for i in range(count):
            if i in held or limits[i] is None:
                continue
            low, high = limits[i]
            if ((angles[i] <= low + 1e-9 and step[i] < 0.0) or
                    (angles[i] >= high - 1e-9 and step[i] > 0.0)):
                found.append(i)
        return found

    def reaching(angles, columns, miss, damping2):
        """The step towards the goal, with the hinges on a limit left out.

        A hinge pushed against its limit cannot give what the step asks of
        it. Taking it out of the solve hands its share to the others,
        which clamping the answer afterwards would not.
        """
        held = set()
        while True:
            used = [om.MVector() if i in held else c
                    for i, c in enumerate(columns)]
            pull = miss * _damped_inverse(used, damping2)
            step = [c * pull for c in used]
            more = stopped(angles, step, held)
            if not more:
                return step
            held.update(more)

    def settle(angles, frames, position, error):
        """Bring the end onto the goal, from these angles."""

        damping2 = floor

        while error > tolerance and tries[0] < iterations:
            columns = columns_of(frames, position)

            miss = target - position
            if error > max_step:
                miss = miss * (max_step / error)

            # raise the damping until a step brings the end closer
            closer = False
            for _ in range(DAMPING_RAISES):
                if tries[0] >= iterations:
                    break
                step = reaching(angles, columns, miss, damping2)
                trial = clamp([a + s for a, s in zip(angles, step)])
                trial_frames, trial_position, trial_error = pose(trial)

                if trial_error < error:
                    closer = True
                    break

                damping2 *= DAMPING_UP
                if max(abs(s) for s in step) < STALL:
                    break

            if not closer:
                break  # as near as this chain gets

            gained = error - trial_error
            angles, frames = trial, trial_frames
            position, error = trial_position, trial_error
            damping2 = max(damping2 / DAMPING_DOWN, floor)

            if gained < tolerance * 1e-3:
                break

        return angles, frames, position, error

    frames, position, error = pose(angles)

    # a seed that is not there yet starts over with the elbow folded, so the
    # solve never sets off from a straight arm
    if error > tolerance and bend is not None and 0 <= elbow < count:
        angles[elbow] = bend
        angles = clamp(angles)
        frames, position, error = pose(angles)

    angles, frames, position, error = settle(angles, frames, position, error)

    if pole is None or not 0 < elbow < count:
        return angles, error

    # ---------------------------------------------- the pole vector
    # The end is where it is going to be. What is left is the room a chain
    # with hinges to spare has around that, and the pole vector uses it to
    # turn the arm about the line from the upper arm to the end until the
    # plane the elbow folds in goes through the pole. The line starts at
    # the hinge before the elbow: that one is on the upper arm, where the
    # first hinge of a shoulder may well sit off to a side of it.
    #
    # That plane is read off the axis of the elbow hinge, which is square
    # to it, and not off where the elbow is: an arm stretched out has its
    # elbow on the line and no side to measure, but its hinge still has an
    # axis. So the pole vector holds all the way to a straight arm, and the
    # arm does not roll over as it straightens.
    # A budget of its own: a goal out of reach has the first stage use its
    # tries up, and an arm that is stretched out towards a goal it cannot
    # get to still has to be turned to the pole, all the way.
    tries[0] = 0
    side = fold_side(rest, axes, tip, elbow, bend)

    def swivel(frames, position):
        """How far the arm is turned off the pole, about the line."""
        base = _row(frames[elbow - 1], 3)
        line = position - base
        if line.length() < 1e-6 * reach:
            return None
        line.normalize()

        to_pole = pole - base
        to_pole = to_pole - line * (to_pole * line)
        hinge = _row(frames[elbow], axes[elbow])
        hinge = hinge - line * (hinge * line)
        if to_pole.length() < 1e-6 * reach or hinge.length() < 1e-6:
            return None  # the pole is on the line, or the hinge along it

        hinge.normalize()
        wanted = (line ^ to_pole.normal()) * side
        return math.atan2((hinge ^ wanted) * line, hinge * wanted), line

    turn = swivel(frames, position)
    scale = 1.0

    while turn and abs(turn[0]) > POLE_TOLERANCE and tries[0] < iterations:
        angle, line = turn
        columns = columns_of(frames, position)

        held = set()
        while True:
            used = [om.MVector() if i in held else c
                    for i, c in enumerate(columns)]

            # what a turn of every hinge does to the swivel: the hinges
            # before the elbow carry its axis around, by as much of their
            # own turn as is about the line
            carry = [(_row(frames[i], axes[i]) * line)
                     if i < elbow and i not in held else 0.0
                     for i in range(count)]

            # ... less what that turn does to the end, taken back by all
            # the hinges together: the part of it in the null space
            drift = om.MVector()
            for c, k in zip(used, carry):
                drift += c * k
            back = drift * _damped_inverse(used, floor * PROJECTION)
            free = [0.0 if i in held else carry[i] - used[i] * back
                    for i in range(count)]

            size = sum(f * f for f in free)
            if size < 1e-12:
                step = None
                break

            ask = max(-MAX_SWIVEL, min(MAX_SWIVEL, angle)) * scale
            step = [f * ask / size for f in free]

            more = stopped(angles, step, held)
            if not more:
                break
            held.update(more)

        if step is None:
            break  # nothing left that turns the arm

        trial = clamp([a + s for a, s in zip(angles, step)])
        trial = settle(trial, *pose(trial))
        trial_turn = swivel(trial[1], trial[2])

        # The end may not pay for the turn - give or take the tolerance: a
        # goal out of reach leaves the end at a distance that every pose
        # along the way matches only to the last digit.
        if (trial_turn and trial[3] <= error + tolerance
                and abs(trial_turn[0]) < abs(angle)):
            angles, frames, position, error = trial
            turn = trial_turn
            scale = min(scale * 2.0, 1.0)
        else:
            scale *= 0.5
            if scale < 1e-3:
                break

    return angles, error


def find_elbow(rest, axes, tip):
    """Which hinge is the elbow: the one that reaches.

    Folding the elbow is what brings the hand in and stretching it is what
    sends it out. So for every hinge, how far the end travels towards and
    away from the hinge before it over a full turn is measured, and the one
    with the longest travel is the elbow. A roll scores nothing, and a
    shoulder hinge only what the offset to the hinge before it gives it.

    It does not look at how the chain is bent, so it gives the same answer
    for an arm drawn straight.

    Returns:
        int: the index of the hinge, or -1 for a chain too short to have one.
    """

    count = len(rest)
    best, best_travel = -1, 0.0

    for hinge in range(1, count):
        spans = []
        for i in range(36):
            angles = [0.0] * count
            angles[hinge] = 2.0 * math.pi * i / 36
            frames, end = forward(rest, axes, tip, angles)
            spans.append((_row(end, 3) - _row(frames[hinge - 1], 3)).length())

        travel = max(spans) - min(spans)
        if travel > best_travel * 1.0001:
            best, best_travel = hinge, travel

    return best


def straight_angle(rest, axes, tip, elbow):
    """The angle of the elbow hinge at which the arm is stretched out.

    Which is where the end is furthest from the hinge before the elbow,
    with every other hinge at rest. An arm that only folds one way, like a
    human one, has its elbow stop here.

    Returns:
        float: radians, between -pi and pi.
    """

    count = len(rest)

    def span(angle):
        angles = [0.0] * count
        angles[elbow] = angle
        frames, end = forward(rest, axes, tip, angles)
        return (_row(end, 3) - _row(frames[elbow - 1], 3)).length()

    # a coarse sweep to find the hill, then narrow down on its top
    samples = 360
    best = max(range(samples),
               key=lambda i: span(-math.pi + 2.0 * math.pi * i / samples))
    low = -math.pi + 2.0 * math.pi * (best - 1) / samples
    high = -math.pi + 2.0 * math.pi * (best + 1) / samples

    for _ in range(60):
        a = low + (high - low) / 3.0
        b = high - (high - low) / 3.0
        if span(a) < span(b):
            low = a
        else:
            high = b

    angle = (low + high) * 0.5
    return math.atan2(math.sin(angle), math.cos(angle))


def fold_side(rest, axes, tip, elbow, bend=None):
    """Which side of its own hinge axis the elbow sticks out on.

    Fold the elbow and it leaves the line from the upper arm to the end, to
    one side or the other of the hinge axis. Which one depends on the way
    the hinge is turned and on which way the arm folds, and it is what
    relates the axis of the hinge to the side the elbow is on.

    Returns:
        float: 1.0 or -1.0.
    """

    count = len(rest)
    angles = [0.0] * count
    if bend is not None:
        angles[elbow] = bend

    frames, end = forward(rest, axes, tip, angles)
    upper = _row(frames[elbow - 1], 3)
    line = _row(end, 3) - upper
    if line.length() < 1e-9:
        return 1.0
    line.normalize()

    out = _row(frames[elbow], 3) - upper
    out = out - line * (out * line)
    hinge = _row(frames[elbow], axes[elbow])

    return 1.0 if (hinge ^ line) * out >= 0.0 else -1.0


def pole_position(rest, axes, tip, elbow, distance, bend=None):
    """Where a pole has to sit to leave the rest pose be.

    Off the line from the upper arm to the end, level with the elbow, on the
    side the elbow folds out to - which is square to the axis of the elbow
    hinge. The solve reads the swivel of the arm off that same axis, so a
    pole put here finds the arm already turned to it.

    Arguments:
        distance (float): how far off the line to put it.
        bend (float): the angle the elbow starts a solve from, which says
            which way the arm folds when the rest pose is straight.

    Returns:
        MVector: a point in the space of the base, or None when the axis of
        the elbow hinge runs along the arm and gives no side.
    """

    count = len(rest)
    if not 0 < elbow < count:
        return None

    frames, end = forward(rest, axes, tip, [0.0] * count)
    base = _row(frames[elbow - 1], 3)
    line = _row(end, 3) - base
    if line.length() < 1e-9:
        return None
    line.normalize()

    hinge = _row(frames[elbow], axes[elbow])
    hinge = hinge - line * (hinge * line)
    if hinge.length() < 1e-6:
        return None

    out = (hinge.normal() ^ line) * fold_side(rest, axes, tip, elbow, bend)

    joint = _row(frames[elbow], 3) - base
    foot = base + line * (joint * line)

    return foot + out.normal() * distance


##########################################################
# THE NODE
##########################################################


class SimpleHingeIk(om.MPxNode):
    """Solve a chain of single axis joints for a goal."""

    goal = None
    rest = None
    axis = None
    seed = None
    tip = None
    blend = None
    pole = None
    use_pole = None
    elbow = None
    bend = None
    use_bend = None
    limited = None
    lower = None
    upper = None
    iterations = None
    tolerance = None
    damping = None
    out_angle = None
    out_offset = None
    out_error = None

    @staticmethod
    def creator():
        return SimpleHingeIk()

    @staticmethod
    def initialize():
        cls = SimpleHingeIk

        matrix = om.MFnMatrixAttribute()
        numeric = om.MFnNumericAttribute()
        enum = om.MFnEnumAttribute()
        unit = om.MFnUnitAttribute()

        cls.goal = matrix.create("goal", "g", om.MFnMatrixAttribute.kDouble)
        matrix.keyable = False

        cls.rest = matrix.create("rest", "r", om.MFnMatrixAttribute.kDouble)
        matrix.array = True
        matrix.keyable = False

        cls.axis = enum.create("axis", "a", 2)
        enum.addField("X", 0)
        enum.addField("Y", 1)
        enum.addField("Z", 2)
        enum.array = True
        enum.keyable = False

        cls.seed = unit.create("seed", "s", om.MFnUnitAttribute.kAngle, 0.0)
        unit.array = True
        unit.keyable = False

        cls.tip = matrix.create("tip", "t", om.MFnMatrixAttribute.kDouble)
        matrix.keyable = False

        cls.blend = numeric.create(
            "blend", "b", om.MFnNumericData.kDouble, 1.0)
        numeric.setMin(0.0)
        numeric.setMax(1.0)
        numeric.keyable = True

        cls.pole = matrix.create("pole", "p", om.MFnMatrixAttribute.kDouble)
        matrix.keyable = False

        cls.use_pole = numeric.create(
            "usePole", "up", om.MFnNumericData.kBoolean, False)
        numeric.keyable = True

        cls.elbow = numeric.create(
            "elbow", "e", om.MFnNumericData.kInt, -1)
        numeric.keyable = False

        cls.bend = unit.create("bend", "bd", om.MFnUnitAttribute.kAngle, 0.0)
        unit.keyable = False

        cls.use_bend = numeric.create(
            "useBend", "ub", om.MFnNumericData.kBoolean, False)
        numeric.keyable = False

        cls.limited = numeric.create(
            "limited", "l", om.MFnNumericData.kBoolean, False)
        numeric.array = True
        numeric.keyable = False

        cls.lower = unit.create("lower", "lo", om.MFnUnitAttribute.kAngle, 0.0)
        unit.array = True
        unit.keyable = False

        cls.upper = unit.create("upper", "hi", om.MFnUnitAttribute.kAngle, 0.0)
        unit.array = True
        unit.keyable = False

        cls.iterations = numeric.create(
            "iterations", "i", om.MFnNumericData.kInt, 200)
        numeric.setMin(1)
        numeric.keyable = True

        cls.tolerance = numeric.create(
            "tolerance", "tol", om.MFnNumericData.kDouble, 1e-4)
        numeric.setMin(0.0)
        numeric.keyable = True

        cls.damping = numeric.create(
            "damping", "d", om.MFnNumericData.kDouble, 0.01)
        numeric.setMin(0.0)
        numeric.keyable = True

        cls.out_angle = unit.create(
            "outAngle", "oa", om.MFnUnitAttribute.kAngle, 0.0)
        unit.array = True
        unit.usesArrayDataBuilder = True
        unit.writable = False
        unit.storable = False

        cls.out_offset = unit.create(
            "outOffset", "oo", om.MFnUnitAttribute.kAngle, 0.0)
        unit.array = True
        unit.usesArrayDataBuilder = True
        unit.writable = False
        unit.storable = False

        cls.out_error = numeric.create(
            "outError", "oe", om.MFnNumericData.kDouble, 0.0)
        numeric.writable = False
        numeric.storable = False

        inputs = (cls.goal, cls.rest, cls.axis, cls.seed, cls.tip, cls.blend,
                  cls.pole, cls.use_pole, cls.elbow,
                  cls.bend, cls.use_bend,
                  cls.limited, cls.lower, cls.upper,
                  cls.iterations, cls.tolerance, cls.damping)
        outputs = (cls.out_angle, cls.out_offset, cls.out_error)

        for attr in inputs + outputs:
            cls.addAttribute(attr)

        for attr in inputs:
            for out in outputs:
                cls.attributeAffects(attr, out)

    def compute(self, plug, data):
        cls = SimpleHingeIk

        attr = plug.attribute()
        if plug.isElement:
            attr = plug.array().attribute()
        if attr not in (cls.out_angle, cls.out_offset, cls.out_error):
            return None

        rest = []
        handle = data.inputArrayValue(cls.rest)
        for i in range(len(handle)):
            handle.jumpToPhysicalElement(i)
            rest.append(handle.inputValue().asMatrix())

        # a hinge with no axis set turns around Z, the default of the plug
        axes = self._read(data, cls.axis, len(rest), 2,
                          lambda h: h.asShort())
        seed = self._read(data, cls.seed, len(rest), 0.0,
                          lambda h: h.asAngle().asRadians())

        limited = self._read(data, cls.limited, len(rest), False,
                             lambda h: h.asBool())
        lower = self._read(data, cls.lower, len(rest), 0.0,
                           lambda h: h.asAngle().asRadians())
        upper = self._read(data, cls.upper, len(rest), 0.0,
                           lambda h: h.asAngle().asRadians())
        limits = [(lo, hi) if on else None
                  for on, lo, hi in zip(limited, lower, upper)]

        # with the blend at zero nothing reads the answer, so skip the work
        blend = data.inputValue(cls.blend).asDouble()
        if blend > 0.0:
            pole = None
            if data.inputValue(cls.use_pole).asBool():
                pole = _row(data.inputValue(cls.pole).asMatrix(), 3)

            bend = None
            if data.inputValue(cls.use_bend).asBool():
                bend = data.inputValue(cls.bend).asAngle().asRadians()

            angles, error = solve(
                rest,
                axes,
                data.inputValue(cls.tip).asMatrix(),
                data.inputValue(cls.goal).asMatrix(),
                seed=seed,
                iterations=data.inputValue(cls.iterations).asInt(),
                tolerance=data.inputValue(cls.tolerance).asDouble(),
                damping=data.inputValue(cls.damping).asDouble(),
                pole=pole,
                elbow=data.inputValue(cls.elbow).asInt(),
                limits=limits,
                bend=bend)
        else:
            angles, error = seed, 0.0

        offsets = [(a - s) * blend for a, s in zip(angles, seed)]

        for attr, values in ((cls.out_angle, angles),
                             (cls.out_offset, offsets)):
            out = data.outputArrayValue(attr)
            builder = out.builder()
            for i, value in enumerate(values):
                builder.addElement(i).setMAngle(om.MAngle(value))
            out.set(builder)
            out.setAllClean()

        handle = data.outputValue(cls.out_error)
        handle.setDouble(error)
        handle.setClean()

        return self

    @staticmethod
    def _read(data, attr, count, default, getter):
        """An array plug as a list of `count` values, holes filled in."""

        found = {}
        handle = data.inputArrayValue(attr)
        for i in range(len(handle)):
            handle.jumpToPhysicalElement(i)
            found[handle.elementLogicalIndex()] = getter(handle.inputValue())

        return [found.get(i, default) for i in range(count)]


##########################################################
# REGISTRATION
##########################################################


def initializePlugin(plugin):
    fn = om.MFnPlugin(plugin, "simple_robot_arm_01", "1.0", "Any")
    fn.registerNode(NODE_NAME, NODE_ID, SimpleHingeIk.creator,
                    SimpleHingeIk.initialize, om.MPxNode.kDependNode)


def uninitializePlugin(plugin):
    om.MFnPlugin(plugin).deregisterNode(NODE_ID)
