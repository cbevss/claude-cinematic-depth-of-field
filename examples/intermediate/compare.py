#!/usr/bin/env python3
"""Defocus sharp.exr with scripts/defocus.py and score it against the Cycles render.

    python compare.py --in out --sheet out/comparison.jpg

Both error figures are measured in sRGB-encoded values (0-255): the sharp
render against the reference shows how much there was to do, the post result
against the reference shows what is left.
"""
import argparse
import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))
import defocus  # noqa: E402
import sheet  # noqa: E402

LENS, FSTOP, FOCUS, SENSOR = 85.0, 2.0, 0.596, 36.0  # as in render_passes.py


def errors(a, b):
    diff = np.abs(defocus.linear_to_srgb(a) - defocus.linear_to_srgb(b)) * 255
    return {"mean_abs": round(float(diff.mean()), 3), "p99": round(float(np.percentile(diff, 99)), 2)}


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--in", dest="folder", type=Path, required=True)
    parser.add_argument("--sheet", type=Path)
    args = parser.parse_args()
    sharp, _ = defocus.read_image(args.folder / "sharp.exr")
    reference, _ = defocus.read_image(args.folder / "reference.exr")
    depth = defocus.read_depth(args.folder / "sharp.exr")
    blur = defocus.signed_blur_px(depth, LENS, FSTOP, FOCUS, SENSOR, sharp.shape[1], model="pinhole")
    post = defocus.defocus([(sharp, blur, None)], max_blur_px=200.0)
    result = {"size": [sharp.shape[1], sharp.shape[0]], "max_blur_px": round(float(np.abs(blur).max()), 1),
              "sharp_vs_reference": errors(sharp, reference), "post_vs_reference": errors(post, reference)}
    print(json.dumps(result, indent=2))
    for name, image in (("sharp", sharp), ("post", post), ("reference", reference)):
        defocus.write_image(args.folder / f"{name}.png", image)
    if args.sheet:
        sheet.make_sheet([(args.folder / "sharp.png", "sharp render + Z"),
                          (args.folder / "post.png", "defocus.py"),
                          (args.folder / "reference.png", "Cycles depth of field")],
                         args.sheet, columns=3, max_width=960)


if __name__ == "__main__":
    main()
