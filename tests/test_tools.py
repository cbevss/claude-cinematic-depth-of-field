"""Command lines, the planner, the templates, and (when present) Blender and Node."""
import json
import os
import shlex
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

import dof_calc
import dof_core
import rack_focus

ROOT = Path(__file__).resolve().parents[1]
PLAN = ROOT / "templates" / "rack-focus-plan.json"
SCHEMA = json.loads((ROOT / "templates" / "rack-focus-plan.schema.json").read_text(encoding="utf-8"))


def run(*args):
    return subprocess.run([sys.executable, *map(str, args)], capture_output=True, text=True, cwd=ROOT)


@pytest.mark.parametrize("script", ["dof_calc.py", "rack_focus.py", "defocus.py", "sheet.py"])
def test_help(script):
    done = run(ROOT / "scripts" / script, "--help")
    assert done.returncode == 0 and "usage:" in done.stdout


def test_calculator_json_and_infinity(capsys):
    assert dof_calc.main(["limits", "--focal", "24", "--fstop", "8", "--focus", "5", "--coc", "0.025", "--json"]) == 0
    data = json.loads(capsys.readouterr().out)
    assert data["far_m"] == "inf" and data["near_m"] < 2.5


def test_calculator_reports_errors(capsys):
    assert dof_calc.main(["limits", "--focal", "50", "--fstop", "2", "--focus", "0.02"]) == 2
    assert "error:" in capsys.readouterr().err
    assert dof_calc.main(["limits", "--focal", "50", "--fstop", "2", "--focus", "3", "--coc-px", "2"]) == 2


def test_template_plan_matches_schema_keys():
    plan = json.loads(PLAN.read_text(encoding="utf-8"))
    assert set(SCHEMA["required"]) <= set(plan) <= set(SCHEMA["properties"])
    mark_keys = set(SCHEMA["properties"]["marks"]["items"]["properties"])
    assert all(set(m) <= mark_keys for m in plan["marks"])
    target_keys = set(SCHEMA["properties"]["targets"]["additionalProperties"]["properties"])
    assert all(set(t) <= target_keys for t in plan["targets"].values())


def test_planner_holds_marks_and_is_sharp_on_them():
    plan = rack_focus.load_plan(PLAN)
    report = rack_focus.evaluate(plan)
    frames = {f["frame"]: f for f in report["frames"]}
    assert frames[1]["focus_m"] == pytest.approx(0.595)
    assert frames[36]["focus_m"] == pytest.approx(0.998)
    assert frames[10]["blur_px"]["bottle"] == pytest.approx(0, abs=1e-6)
    assert report["warnings"] == []
    assert max(f["focus_m"] for f in report["frames"]) > 0.998  # the settle overshoot
    assert report["frames_with_no_target_sharp"]


def test_planner_warns_when_the_rack_cannot_be_seen():
    plan = rack_focus.load_plan(PLAN)
    plan["fstop"] = 64
    assert any("will not see a rack" in w for w in rack_focus.evaluate(plan)["warnings"])


def test_overshoot_past_a_distant_target_stays_finite():
    plan = rack_focus.load_plan(PLAN)
    plan["targets"]["carton"]["distance_m"] = 100.0
    report = rack_focus.evaluate(plan)
    assert max(f["focus_m"] for f in report["frames"]) <= 400.0
    json.dumps(report, allow_nan=False)


def test_solve_pinhole_gives_the_cycles_fstop(capsys):
    assert dof_calc.main(["solve", "--focal", "100", "--near", "0.55", "--far", "0.57", "--coc", "0.0375",
                          "--model", "pinhole", "--json"]) == 0
    data = json.loads(capsys.readouterr().out)
    near, far = dof_core.limits_m(100, data["widest_fstop"], 0.0375, data["focus_m"], "pinhole")
    assert (near, far) == pytest.approx((0.55, 0.57), abs=1e-5)


def test_planner_rejects_bad_plans(tmp_path):
    plan = rack_focus.load_plan(PLAN)
    plan["marks"][1]["target"] = "nobody"
    path = tmp_path / "bad.json"
    path.write_text(json.dumps(plan), encoding="utf-8")
    assert rack_focus.main([str(path)]) == 2


def test_planner_csv(tmp_path):
    assert rack_focus.main([str(PLAN), "--csv", str(tmp_path / "p.csv")]) == 0
    lines = (tmp_path / "p.csv").read_text(encoding="utf-8").splitlines()
    assert len(lines) == 37 and lines[0].startswith("frame,focus_m,blur_px_bottle")


# DOF_BLENDER may be a path or a command that launches Blender (for example a queueing wrapper).
BLENDER = os.environ.get("DOF_BLENDER") or os.environ.get("BLENDER") or shutil.which("blender")


@pytest.mark.skipif(BLENDER is None, reason="Blender not found (set DOF_BLENDER)")
def test_blender_keys_match_the_plan(tmp_path):
    script = tmp_path / "check.py"
    script.write_text(f"""
import sys
sys.path[:0] = [{str(ROOT / 'scripts')!r}, {str(ROOT / 'examples')!r}]
import bpy, blender_rack_focus, product_scene, rack_focus, dof_core
cam = product_scene.build(64, 36, 1)
plan = rack_focus.load_plan(__import__('pathlib').Path({str(PLAN)!r}))
report = blender_rack_focus.apply_plan(bpy.context.scene, cam, plan, match_real_lens=True)
for row in report['frames']:
    bpy.context.scene.frame_set(row['frame'])
    assert abs(cam.data.dof.focus_distance - row['focus_m']) < 1e-5
    want = dof_core.pinhole_fstop_for_thin_lens(85, 2.0, row['focus_m'])
    assert abs(cam.data.dof.aperture_fstop - want) < 1e-5
assert abs(report['frames'][0]['focus_m'] - 0.595) < 0.002
# A portrait render with AUTO fit shows 20.25 mm across the image: never reframe it silently.
render = bpy.context.scene.render
render.resolution_x, render.resolution_y, cam.data.sensor_fit = 36, 64, 'AUTO'
try:
    blender_rack_focus.apply_plan(bpy.context.scene, cam, plan)
    raise SystemExit('a mismatched camera was accepted')
except ValueError as problem:
    assert '20.25' in str(problem), problem
plan['sensor_width_mm'] = 20.25
blender_rack_focus.apply_plan(bpy.context.scene, cam, plan)
assert cam.data.sensor_fit == 'AUTO' and cam.data.sensor_width == 36
print('BLENDER-OK')
""", encoding="utf-8")
    launcher = [BLENDER] if os.path.isfile(BLENDER) else shlex.split(BLENDER)
    done = subprocess.run([*launcher, "-b", "-t", "4", "--python-exit-code", "1", "--python", str(script)],
                          capture_output=True, text=True, timeout=600)
    assert done.returncode == 0 and "BLENDER-OK" in done.stdout, done.stdout[-2000:] + done.stderr[-2000:]


NODE = shutil.which("node")
THREE = ROOT / "examples" / "threejs" / "node_modules" / "three"


@pytest.mark.skipif(NODE is None, reason="Node.js not found")
def test_javascript_blur_formula_matches_python(tmp_path):
    source = (ROOT / "examples" / "threejs" / "lens-dof-pass.js").read_text(encoding="utf-8")
    start = source.index("export function blurDiameterPx")
    end = source.index("const vertexShader")
    module = tmp_path / "formulas.mjs"
    module.write_text(source[start:end] + "\nconsole.log(JSON.stringify([blurDiameterPx(1.5, "
                      "{lensMm:85,fstop:2,focus:0.6,sensorWidthMm:36,widthPx:640}), "
                      "verticalFovDegrees(85, 36, 16/9)]));", encoding="utf-8")
    done = subprocess.run([NODE, str(module)], capture_output=True, text=True, check=True)
    blur, fov = json.loads(done.stdout)
    import math

    import dof_core as core

    assert blur == pytest.approx(core.mm_to_px(core.blur_mm(85, 2, 0.6, 1.5), 36, 640))
    assert fov == pytest.approx(math.degrees(2 * math.atan(36 * 9 / 16 / 170)))
