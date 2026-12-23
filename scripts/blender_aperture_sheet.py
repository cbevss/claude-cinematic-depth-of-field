"""Render the scene camera at a series of apertures, or with several aperture shapes.

    blender -b shot.blend -t 4 --python-exit-code 1 --python blender_aperture_sheet.py -- \
        --fstops 1.4 2.8 5.6 11 --focus 0.6 --out renders/

--scene-script PATH runs a Python file defining build(width, height, samples)
first, instead of using an opened .blend. --shapes renders round, 6-blade,
3-blade turned 20 degrees and 2x ratio at the first f-stop. Files are written as
PNG with a manifest.json that scripts/sheet.py turns into a labelled sheet.
"""
import argparse
import importlib.util
import json
import math
import sys
from pathlib import Path

import bpy

SHAPES = [("round", 0, 0.0, 1.0), ("6 blades", 6, 0.0, 1.0),
          ("3 blades, 20 deg", 3, 20.0, 1.0), ("ratio 2.0", 0, 0.0, 2.0)]


def load_scene(path: Path, width: int, height: int, samples: int):
    spec = importlib.util.spec_from_file_location(path.stem, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.build(width, height, samples)


def main(argv):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter,
                                     prog="blender -b --python blender_aperture_sheet.py --")
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--fstops", type=float, nargs="+", default=[1.4, 2.8, 5.6, 11.0])
    parser.add_argument("--focus", type=float, help="focus distance in m (default: keep the camera's)")
    parser.add_argument("--shapes", action="store_true")
    parser.add_argument("--scene-script", type=Path)
    parser.add_argument("--width", type=int, default=480)
    parser.add_argument("--height", type=int, default=270)
    parser.add_argument("--samples", type=int, default=96)
    args = parser.parse_args(argv)
    if args.scene_script:
        camera = load_scene(args.scene_script.resolve(), args.width, args.height, args.samples)
        scene = bpy.context.scene
    else:
        scene = bpy.context.scene
        camera = scene.camera
        scene.render.resolution_x, scene.render.resolution_y = args.width, args.height
        scene.render.resolution_percentage = 100
        scene.cycles.samples = args.samples
    if camera is None:
        raise SystemExit("error: the scene has no camera")
    # Keys or drivers on the lens data would be re-evaluated at render time and undo
    # the settings below. Clearing keeps the current frame's values; nothing is saved.
    camera.data.animation_data_clear()
    dof = camera.data.dof
    dof.use_dof = True
    if args.focus:
        dof.focus_object, dof.focus_distance = None, args.focus
    args.out.mkdir(parents=True, exist_ok=True)
    settings = scene.render.image_settings
    if hasattr(settings, "media_type"):  # Blender 5.x: a file set to video or multilayer EXR rejects PNG
        settings.media_type = "IMAGE"
    settings.file_format = "PNG"
    jobs = ([(label, args.fstops[0], b, r, ratio) for label, b, r, ratio in SHAPES] if args.shapes
            else [(f"f/{n:g}", n, dof.aperture_blades, math.degrees(dof.aperture_rotation), dof.aperture_ratio)
                  for n in args.fstops])
    manifest = []
    for index, (label, fstop, blades, rotation, ratio) in enumerate(jobs):
        dof.aperture_fstop, dof.aperture_blades = fstop, blades
        dof.aperture_rotation, dof.aperture_ratio = math.radians(rotation), ratio
        name = f"{'shape' if args.shapes else 'fstop'}_{index:02d}.png"
        scene.render.filepath = str((args.out / name).resolve())
        bpy.ops.render.render(write_still=True)
        manifest.append({"file": name, "label": f"{label}" if not args.shapes else f"{label}, f/{fstop:g}"})
    info = {"blender": bpy.app.version_string, "lens_mm": camera.data.lens,
            "focus_m": None if dof.focus_object else dof.focus_distance,
            "focus_object": dof.focus_object.name if dof.focus_object else None, "images": manifest}
    (args.out / "manifest.json").write_text(json.dumps(info, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else [])
