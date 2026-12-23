"""Bake a rack-focus plan onto a Blender camera as per-frame keys.

Run in background mode:

    blender -b shot.blend -t 4 --python-exit-code 1 --python blender_rack_focus.py -- \
        --plan plan.json --camera Camera --save shot_racked.blend

Each target with an "object" is measured on every frame as planar depth along
the camera's view axis, so moving subjects and moving cameras are followed.
The script clears the camera's focus_object (it would override focus_distance),
enables depth of field, and keys dof.focus_distance on every frame.

--match-real-lens also keys aperture_fstop so that Cycles, whose field of view
does not change with focus, produces the blur size of a real lens at the
planned f-number.

The plan's lens_mm and sensor_width_mm must describe the shot as framed. If they
disagree with the camera the script stops and prints the camera's values rather
than changing the framing; --set-lens applies the plan's values instead.

One Blender unit is taken as one metre: Cycles sizes its aperture that way
regardless of the scene's unit scale.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import dof_core as core  # noqa: E402
import rack_focus  # noqa: E402


def planar_depth(camera, obj) -> float:
    """Distance from camera to obj measured along the view axis (camera -Z)."""
    matrix = camera.matrix_world
    forward = -matrix.col[2].to_3d().normalized()
    return (obj.matrix_world.translation - matrix.translation).dot(forward)


def apply_plan(scene, camera, plan: dict, match_real_lens: bool = False,
               set_lens: bool = False) -> dict:
    """Key the camera and return the planner's report for the measured distances."""
    import bpy

    rack_focus.check_plan(plan)
    if camera.type != "CAMERA":
        raise ValueError(f"'{camera.name}' is not a camera")
    data = camera.data
    if set_lens:
        data.lens = plan["lens_mm"]
        data.sensor_width = plan["sensor_width_mm"]
        data.sensor_fit = "HORIZONTAL"
    else:
        r = scene.render
        shown = core.image_width_on_sensor_mm(data.sensor_width, data.sensor_height, data.sensor_fit,
                                              r.resolution_x * r.pixel_aspect_x, r.resolution_y * r.pixel_aspect_y)
        if abs(data.lens - plan["lens_mm"]) > 0.01 * data.lens or abs(shown - plan["sensor_width_mm"]) > 0.01 * shown:
            raise ValueError(f"the camera is {data.lens:.4g} mm with {shown:.4g} mm of sensor across the image, the "
                             f"plan says {plan['lens_mm']} and {plan['sensor_width_mm']}; correct lens_mm and "
                             "sensor_width_mm in the plan, or pass --set-lens to change the camera's framing")
    cache: dict[int, dict[str, float]] = {}

    def distances_for(_plan, frame):
        if frame not in cache:
            scene.frame_set(frame)
            depsgraph = bpy.context.evaluated_depsgraph_get()
            eye = camera.evaluated_get(depsgraph)
            found = {}
            for name, target in plan["targets"].items():
                if target.get("object"):
                    obj = bpy.data.objects.get(target["object"])
                    if obj is None:
                        raise ValueError(f"target '{name}': no object called {target['object']!r}")
                    depth = planar_depth(eye, obj.evaluated_get(depsgraph))
                else:
                    depth = float(target["distance_m"])
                depth += float(target.get("offset_m", 0.0))
                if depth <= plan["lens_mm"] / 1000.0:
                    raise ValueError(f"target '{name}' is at {depth:.3f} m on frame {frame}: behind or too close")
                found[name] = depth
            cache[frame] = found
        return cache[frame]

    report = rack_focus.evaluate(plan, distances_for)
    dof = data.dof
    dof.use_dof = True
    dof.focus_object = None
    dof.aperture_fstop = plan["fstop"]
    for row in report["frames"]:
        dof.focus_distance = row["focus_m"]
        dof.keyframe_insert("focus_distance", frame=row["frame"])
        if match_real_lens:
            dof.aperture_fstop = core.pinhole_fstop_for_thin_lens(plan["lens_mm"], plan["fstop"], row["focus_m"])
            dof.keyframe_insert("aperture_fstop", frame=row["frame"])
    return report


def main(argv: list[str]) -> int:
    import bpy

    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter,
                                     prog="blender -b file.blend --python blender_rack_focus.py --")
    parser.add_argument("--plan", type=Path, required=True)
    parser.add_argument("--camera", help="camera object name (default: the scene camera)")
    parser.add_argument("--match-real-lens", action="store_true")
    parser.add_argument("--set-lens", action="store_true",
                        help="give the camera the plan's lens and sensor width (changes the framing)")
    parser.add_argument("--set-range", action="store_true", help="set the scene frame range to the plan")
    parser.add_argument("--save", type=Path, help="save the result to this .blend")
    parser.add_argument("--report", type=Path, help="write the report as JSON")
    args = parser.parse_args(argv)
    scene = bpy.context.scene
    camera = bpy.data.objects.get(args.camera) if args.camera else scene.camera
    if camera is None:
        raise SystemExit(f"error: no camera {args.camera!r} in this file")
    try:
        plan = rack_focus.load_plan(args.plan)
        report = apply_plan(scene, camera, plan, args.match_real_lens, args.set_lens)
    except ValueError as problem:
        raise SystemExit(f"error: {problem}") from None
    if args.set_range:
        scene.frame_start, scene.frame_end = report["frames"][0]["frame"], report["frames"][-1]["frame"]
        scene.render.fps = int(round(plan["fps"]))
        scene.render.fps_base = scene.render.fps / plan["fps"]
    print(f"keyed {len(report['frames'])} frames on {camera.name}")
    for warning in report["warnings"]:
        print(f"warning: {warning}")
    if args.report:
        args.report.parent.mkdir(parents=True, exist_ok=True)
        args.report.write_text(json.dumps(report, indent=2), encoding="utf-8")
    if args.save:
        args.save.parent.mkdir(parents=True, exist_ok=True)
        bpy.ops.wm.save_as_mainfile(filepath=str(args.save.resolve()))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []))
