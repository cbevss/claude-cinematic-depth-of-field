"""Render the tabletop twice: sharp with a depth pass, and with Cycles depth of field.

    blender -b -t 4 --python-exit-code 1 --python render_passes.py -- --out out
"""
import argparse
import sys
from pathlib import Path

import bpy

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import product_scene  # noqa: E402

LENS, FSTOP, FOCUS = 85.0, 2.0, 0.596


def render(scene, path: Path):
    settings = scene.render.image_settings
    settings.media_type = "MULTI_LAYER_IMAGE"  # Blender 5.x; 4.x has only file_format
    settings.file_format = "OPEN_EXR_MULTILAYER"
    settings.color_depth = "32"
    scene.render.filepath = str(path.resolve())
    bpy.ops.render.render(write_still=True)


def main(argv):
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--width", type=int, default=960)
    parser.add_argument("--samples", type=int, default=96)
    args = parser.parse_args(argv)
    camera = product_scene.build(args.width, args.width * 9 // 16, args.samples)
    scene = bpy.context.scene
    scene.view_layers[0].use_pass_z = True
    args.out.mkdir(parents=True, exist_ok=True)

    camera.data.dof.use_dof = False  # depth passes are unusable with camera DoF on
    render(scene, args.out / "sharp.exr")

    dof = camera.data.dof
    dof.use_dof, dof.aperture_fstop, dof.focus_distance = True, FSTOP, FOCUS
    scene.cycles.samples = args.samples * 2
    render(scene, args.out / "reference.exr")
    print(f"lens {LENS} mm, f/{FSTOP}, focus {FOCUS} m")


if __name__ == "__main__":
    main(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else [])
