"""Build each example in its own empty scene. Run with mayapy only."""

import os
from pathlib import Path
import sys
import traceback

import maya.standalone


ROOT = Path(__file__).resolve().parents[1]
COMPONENTS = ROOT / "components"


def check_brows(cmds):
    def position(node):
        return cmds.xform("eyebrows_C0_" + node, q=True, ws=True, t=True)

    def check_center():
        control = position("center_ctl")
        joint = position("center_jnt")
        assert max(abs(a - b) for a, b in zip(control, joint)) < 1e-5
        return control

    start = check_center()
    cmds.move(0, 0.4, 0, "eyebrows_C0_innerL_ctl", relative=True, worldSpace=True)
    mid = check_center()
    assert abs(mid[1] - start[1] - 0.2) < 1e-5
    cmds.move(0, 0, 0.3, "eyebrows_C0_center_ctl", relative=True, worldSpace=True)
    assert abs(check_center()[2] - mid[2] - 0.3) < 1e-5


def run():
    from maya import cmds
    cmds.loadPlugin("mgear_solvers", quiet=True)
    import mgear
    from mgear.shifter import io

    print("Maya", cmds.about(version=True), "mGear", mgear.VERSION, mgear.__file__)
    examples = sorted((ROOT / "guides").glob("simple_*.sgt"))
    assert examples and {p.stem for p in examples} == {
        p.name for p in COMPONENTS.glob("simple_*") if p.is_dir()
    }
    failures = []
    for path in examples:
        try:
            cmds.file(new=True, force=True)
            rig = io.build_from_file(str(path))
            matching = [c for c in rig.components.values()
                        if c.guide.compType == path.stem]
            assert matching, "Expected component missing from build"
            for component in matching:
                module = sys.modules[type(component).__module__]
                assert Path(module.__file__).resolve().parent == COMPONENTS / path.stem
            assert cmds.ls("*_ctl", type="transform") and cmds.ls(type="joint")
            if path.stem == "simple_eyebrows_01":
                check_brows(cmds)
            cycles = cmds.cycleCheck(all=True, list=True)
            assert not cycles, cycles
            print("PASS", path.stem, len(matching), "instance(s)")
        except Exception:
            traceback.print_exc()
            print("FAIL", path.stem)
            failures.append(path.stem)
    if failures:
        raise RuntimeError("Failed builds: " + ", ".join(failures))


if __name__ == "__main__":
    os.environ["MGEAR_SHIFTER_COMPONENT_PATH"] = str(COMPONENTS)
    if os.environ.get("MGEAR_SCRIPTS"):
        sys.path.insert(0, os.environ["MGEAR_SCRIPTS"])
    maya.standalone.initialize(name="python")
    try:
        run()
    finally:
        maya.standalone.uninitialize()
