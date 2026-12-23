"""Render the tabletop rack focus: bottle to carton, keyed from a plan.

    blender -b -t 4 --python-exit-code 1 --python render_rack.py -- --out out/frames
"""
import argparse
import sys
from pathlib import Path

import bpy

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "scripts"), str(ROOT / "examples")]
import blender_rack_focus  # noqa: E402
import product_scene  # noqa: E402
import rack_focus  # noqa: E402


def main(argv):
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--plan", type=Path, default=ROOT / "templates" / "rack-focus-plan.json")
    parser.add_argument("--samples", type=int, default=64)
    parser.add_argument("--resume", action="store_true", help="skip frames that already exist")
    args = parser.parse_args(argv)
    plan = rack_focus.load_plan(args.plan)
    camera = product_scene.build(plan["width_px"], plan["width_px"] * 9 // 16, args.samples)
    scene = bpy.context.scene
    report = blender_rack_focus.apply_plan(scene, camera, plan, match_real_lens=True)
    args.out.mkdir(parents=True, exist_ok=True)
    scene.render.image_settings.file_format = "PNG"
    for row in report["frames"]:
        scene.frame_set(row["frame"])
        keyed = camera.data.dof.focus_distance
        if abs(keyed - row["focus_m"]) > 1e-5:
            raise SystemExit(f"error: frame {row['frame']} evaluates to {keyed}, planned {row['focus_m']}")
        path = args.out / f"frame_{row['frame']:03d}.png"
        if args.resume and path.exists():
            continue
        scene.render.filepath = str(path.resolve())
        bpy.ops.render.render(write_still=True)
    print(f"rendered {len(report['frames'])} frames; keyed focus matched the plan on every one")


if __name__ == "__main__":
    main(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else [])
