#!/usr/bin/env python3
"""Defocus a sharp render in post from its depth pass, with a lens-based blur size.

    defocus.py --image beauty.exr --depth beauty.exr --lens 50 --fstop 2 \
        --focus 3 --sensor-width 36 --out defocused.png

Sequences: put #### in the file names and give --frames FIRST LAST. --focus-csv
takes the file written by rack_focus.py --csv, so a rack can be added in post:

    defocus.py --image shot_####.exr --depth shot_####.exr --frames 1 36 \
        --focus-csv focus.csv --lens 85 --fstop 2 --out comp_####.exr

The image is processed in linear light, so bright points keep their energy and
become discs. Depth must be planar Z in metres (Blender's Depth pass), supplied
as .exr (needs the OpenEXR package), .npy, or a 16-bit .png with --depth-range.

Method: pixels are split into layers by signed blur size; each layer is convolved
with an aperture-shaped kernel and composited from far to near, then normalised
by coverage. A single view holds no information about surfaces hidden behind a
foreground object, so wide blur across a strong depth edge is approximate. For a
clean result render foreground and background separately and pass them as
--layer image depth, farthest first.

Needs numpy, scipy and Pillow.
"""
from __future__ import annotations

import argparse
import csv
import math
import re
import sys
from pathlib import Path

import dof_core as core


def _require(module: str, package: str):
    import importlib

    try:
        return importlib.import_module(module)
    except ImportError:
        raise SystemExit(f"error: this needs '{package}': python -m pip install {package}") from None


def srgb_to_linear(a):
    np = _require("numpy", "numpy")
    return np.where(a <= 0.04045, a / 12.92, ((np.maximum(a, 0.04045) + 0.055) / 1.055) ** 2.4)


def linear_to_srgb(a):
    np = _require("numpy", "numpy")
    a = np.clip(a, 0.0, 1.0)
    return np.where(a <= 0.0031308, a * 12.92, 1.055 * np.maximum(a, 0.0031308) ** (1 / 2.4) - 0.055)


def aperture_kernel(diameter_px: float, blades: int = 0, rotation: float = 0.0, ratio: float = 1.0):
    """Normalised anti-aliased kernel. ratio > 1 gives tall ovals, as in Blender."""
    np = _require("numpy", "numpy")
    if blades and blades < 3:
        raise ValueError("blades must be 0 (round) or at least 3")
    if ratio <= 0:
        raise ValueError("ratio must be greater than zero")
    radius = max(diameter_px, 0.0) / 2.0
    half_x, half_y = int(math.ceil(radius / ratio + 0.5)), int(math.ceil(radius + 0.5))
    sub = 4
    offsets = (np.arange(sub) + 0.5) / sub - 0.5
    x = (np.arange(-half_x, half_x + 1)[None, :, None, None] + offsets[None, None, None, :]) * ratio
    y = np.arange(-half_y, half_y + 1)[:, None, None, None] + offsets[None, None, :, None]
    x, y = np.broadcast_arrays(x, y)
    if blades:
        angle = np.arctan2(-y, x) - rotation - math.pi  # Blender: first vertex at -x
        sector = 2 * math.pi / blades
        local = np.mod(angle, sector) - sector / 2
        limit = radius * math.cos(math.pi / blades) / np.cos(local)
    else:
        limit = radius
    kernel = (np.hypot(x, y) <= limit).mean(axis=(2, 3))
    if kernel.sum() <= 0:
        kernel = np.zeros_like(kernel)
        kernel[half_y, half_x] = 1.0
    return (kernel / kernel.sum()).astype(np.float32)


def signed_blur_px(depth, lens_mm, fstop, focus_m, sensor_width_mm, width_px, model="thin"):
    """Blur diameter per pixel: negative in front of focus, positive behind."""
    np = _require("numpy", "numpy")
    core.blur_mm(lens_mm, fstop, focus_m, focus_m, model)  # validates the lens values
    depth = np.asarray(depth, dtype=np.float64)
    lever = focus_m * 1000.0 - lens_mm if model == "thin" else focus_m * 1000.0
    at_infinity = core.mm_to_px(lens_mm**2 / (fstop * lever), sensor_width_mm, width_px)
    safe = np.where(np.isfinite(depth) & (depth > 0), depth, np.inf)
    return (at_infinity * (1.0 - focus_m / safe)).astype(np.float32)


def layered_defocus(rgb, blur_px, blades=0, rotation=0.0, ratio=1.0, step_px=1.5,
                    max_blur_px=96.0, alpha=None, fill_hidden=True):
    """Return premultiplied linear RGB and coverage.

    rgb is HxWx3 linear, blur_px HxW signed diameters. Layer spacing is step_px
    in diameter up to 8 px of blur and grows with blur beyond that.
    """
    np = _require("numpy", "numpy")
    signal = _require("scipy.signal", "scipy")
    rgb = np.asarray(rgb, dtype=np.float32)
    blur_px = np.clip(np.asarray(blur_px, dtype=np.float32), -max_blur_px, max_blur_px)
    if rgb.shape[:2] != blur_px.shape:
        raise ValueError(f"image {rgb.shape[:2]} and depth {blur_px.shape} differ in size")
    coverage = np.ones(blur_px.shape, np.float32) if alpha is None else np.asarray(alpha, np.float32)

    # Warp so that equal steps are step_px near focus and about step/8 relative far from it.
    knee = 8.0
    warped = np.sign(blur_px) * np.where(np.abs(blur_px) <= knee, np.abs(blur_px),
                                         knee * (1 + np.log(np.maximum(np.abs(blur_px), knee) / knee)))
    index = np.round(warped / step_px).astype(np.int32)

    out = np.zeros(rgb.shape, np.float32)
    total = np.zeros(blur_px.shape, np.float32)
    filled = False
    for level in sorted(np.unique(index[coverage > 0]), reverse=True):  # far first
        own = (index == level) * coverage
        diameter = float(np.abs(blur_px[own > 0]).mean())
        # A foreground about to be laid over the background: extend the visible
        # background into the region it hides, so its soft edge has something to show.
        if level < 0 and not filled and fill_hidden and (total > 0.5).any():
            out, total = _extend(out, total)
            filled = True
        # Colour comes from this layer's own pixels. Opacity also counts the next
        # nearer layer's, so a smooth surface split between two layers does not let
        # whatever is behind it show through.
        under = ((index == level) | (index == level - 1)) * coverage
        if diameter <= 1.0:
            layer_c, own_a, under_a = rgb * own[..., None], own, own
        else:
            kernel = aperture_kernel(diameter, blades, rotation, ratio)
            if level < 0:
                kernel = kernel[::-1, ::-1]  # discs in front of focus are point-inverted
            pad = max(kernel.shape) // 2 + 1
            stack = np.dstack([rgb * own[..., None], own, under])
            stack = np.pad(stack, ((pad, pad), (pad, pad), (0, 0)), mode="edge")
            done = np.stack([signal.fftconvolve(stack[..., c], kernel, mode="same") for c in range(5)], -1)
            done = np.clip(done[pad:-pad, pad:-pad], 0.0, None).astype(np.float32)
            layer_c, own_a, under_a = done[..., :3], done[..., 3], done[..., 4]
        keep = np.where(own_a > 1e-4, np.clip(under_a, 0.0, 1.0), 0.0)
        keep = np.where(keep > 0.999, 1.0, np.where(keep < 1e-4, 0.0, keep)).astype(np.float32)
        scale = np.where(own_a > 1e-4, keep / np.maximum(own_a, 1e-4), 0.0)
        out = layer_c * scale[..., None] + out * (1.0 - keep[..., None])
        total = keep + total * (1.0 - keep)
    return out, total


def _extend(out, total):
    """Give every pixel without solid coverage the colour of the nearest one that has it."""
    np = _require("numpy", "numpy")
    ndimage = _require("scipy.ndimage", "scipy")
    colour = out / np.maximum(total, 1e-6)[..., None]
    _, (iy, ix) = ndimage.distance_transform_edt(total <= 0.5, return_indices=True)
    return colour[iy, ix].astype(np.float32), np.ones(total.shape, np.float32)


def defocus(layers, **options):
    """Composite several (rgb, blur_px, alpha) layers, farthest first."""
    np = _require("numpy", "numpy")
    out, total = None, None
    for rgb, blur_px, alpha in layers:
        # Separate layers carry their own hidden detail, so nothing is extrapolated.
        colour, cover = layered_defocus(rgb, blur_px, alpha=alpha, fill_hidden=len(layers) == 1, **options)
        if out is None:
            out, total = colour, cover
        else:
            out = colour + out * (1.0 - cover[..., None])
            total = cover + total * (1.0 - cover)
    return out / np.maximum(total, 1e-6)[..., None]


def read_image(path: Path):
    """Return (linear RGB float32, alpha or None)."""
    np = _require("numpy", "numpy")
    if path.suffix.lower() == ".exr":
        data = _read_exr(path)
        for name in ("RGBA", "RGB"):
            found = [k for k in data if k == name or k.endswith("Combined") or k.endswith("." + name)]
            if found:
                pixels = data[found[0]]
                rgb = pixels[..., :3].astype(np.float32)
                if pixels.shape[-1] == 4:  # EXR colour is premultiplied
                    a = pixels[..., 3].astype(np.float32)
                    return rgb / np.maximum(a, 1e-6)[..., None], a
                return rgb, None
        raise SystemExit(f"error: {path} has no RGB or Combined channels (found {sorted(data)})")
    pil = _require("PIL.Image", "Pillow")
    with pil.open(path) as img:
        has_alpha = img.mode in ("RGBA", "LA", "PA")
        a = np.asarray(img.convert("RGBA"), dtype=np.float32) / 255.0
    return srgb_to_linear(a[..., :3]).astype(np.float32), (a[..., 3] if has_alpha else None)


def _read_exr(path: Path) -> dict:
    exr = _require("OpenEXR", "OpenEXR")
    with exr.File(str(path)) as handle:
        return {name: channel.pixels.copy() for part in handle.parts for name, channel in part.channels.items()}


def read_depth(path: Path, depth_range=None):
    """Planar depth in metres, HxW."""
    np = _require("numpy", "numpy")
    suffix = path.suffix.lower()
    if suffix == ".npy":
        depth = np.load(path, allow_pickle=False)
    elif suffix == ".exr":
        data = _read_exr(path)
        names = [k for k in data if k == "Z" or k.endswith(".Z") or k == "V" or k.endswith("Depth.V")]
        if not names:
            raise SystemExit(f"error: {path} has no Z channel (found {sorted(data)}); enable the Depth pass")
        depth = data[names[0]]
    else:
        if not depth_range:
            raise SystemExit("error: a PNG depth map needs --depth-range NEAR FAR (black = near, white = far)")
        pil = _require("PIL.Image", "Pillow")
        with pil.open(path) as img:
            raw = np.asarray(img)
        if raw.ndim != 2 or raw.dtype.itemsize < 2:
            raise SystemExit("error: depth PNG must be single-channel 16-bit; 8 bits bands the blur")
        depth = depth_range[0] + raw.astype(np.float64) / 65535.0 * (depth_range[1] - depth_range[0])
    if depth.ndim != 2:
        raise SystemExit(f"error: depth must be two-dimensional, got shape {depth.shape}")
    return depth.astype(np.float32)


def write_image(path: Path, linear):
    np = _require("numpy", "numpy")
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.suffix.lower() == ".exr":
        exr = _require("OpenEXR", "OpenEXR")
        header = {"compression": exr.ZIP_COMPRESSION, "type": exr.scanlineimage}
        exr.File(header, {"RGB": np.ascontiguousarray(linear, np.float32)}).write(str(path))
        return
    pil = _require("PIL.Image", "Pillow")
    # A fixed dither of +-half a code value hides banding in wide gradients.
    noise = np.random.default_rng(0).random(linear.shape) - 0.5
    pil.fromarray(np.clip(linear_to_srgb(linear) * 255 + noise + 0.5, 0, 255).astype(np.uint8)).save(path)


def frame_path(path: Path, frame: int | None) -> Path:
    """Replace a run of # in the file name with the zero-padded frame number."""
    if frame is None:
        return path
    return path.with_name(re.sub(r"#+", lambda m: str(frame).zfill(len(m.group())), path.name))


def read_focus_csv(path: Path) -> dict[int, float]:
    """Frame to focus distance, from the CSV written by rack_focus.py."""
    with path.open(newline="", encoding="utf-8") as handle:
        try:
            return {int(row["frame"]): float(row["focus_m"]) for row in csv.DictReader(handle)}
        except (KeyError, TypeError, ValueError):
            raise ValueError(f"{path} needs numeric 'frame' and 'focus_m' columns") from None


def process(pairs, focus_m: float, out: Path, args) -> None:
    layers = []
    for image_path, depth_path in pairs:
        rgb, alpha = read_image(image_path)
        depth = read_depth(depth_path, args.depth_range)
        if depth.shape != rgb.shape[:2]:
            raise ValueError(f"{image_path.name} is {rgb.shape[:2]} but {depth_path.name} is {depth.shape}")
        blur = signed_blur_px(depth, args.lens, args.fstop, focus_m, args.sensor_width, rgb.shape[1], args.model)
        clipped = float((abs(blur) > args.max_blur_px).mean())
        if clipped > 0:
            print(f"warning: {clipped:.1%} of {image_path.name} exceeds --max-blur-px and is clipped",
                  file=sys.stderr)
        layers.append((rgb, blur, alpha))
    write_image(out, defocus(layers, blades=args.blades, rotation=math.radians(args.rotation), ratio=args.ratio,
                             max_blur_px=args.max_blur_px, step_px=args.step_px))
    print(f"wrote {out}")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--image", type=Path, help="sharp beauty image (.exr, .png, .jpg)")
    parser.add_argument("--depth", type=Path, help="depth for --image")
    parser.add_argument("--layer", nargs=2, action="append", metavar=("IMAGE", "DEPTH"), type=Path,
                        help="layered input, farthest first; repeatable")
    parser.add_argument("--depth-range", nargs=2, type=float, metavar=("NEAR", "FAR"))
    parser.add_argument("--lens", type=float, required=True, help="focal length in mm")
    parser.add_argument("--fstop", type=float, required=True)
    parser.add_argument("--focus", type=float, help="focus depth in m")
    parser.add_argument("--focus-csv", type=Path, help="per-frame focus from rack_focus.py --csv")
    parser.add_argument("--frames", nargs=2, type=int, metavar=("FIRST", "LAST"),
                        help="process a sequence; file names then need a run of #")
    parser.add_argument("--sensor-width", type=float, default=36.0, help="mm of sensor across the image width (a 36 mm Blender sensor in 9:16 shows 20.25)")
    parser.add_argument("--model", choices=core.MODELS, default="thin", help="pinhole matches Cycles")
    parser.add_argument("--blades", type=int, default=0)
    parser.add_argument("--rotation", type=float, default=0.0, help="blade rotation in degrees")
    parser.add_argument("--ratio", type=float, default=1.0, help="2.0 gives 2x anamorphic-style tall ovals")
    parser.add_argument("--max-blur-px", type=float, default=96.0)
    parser.add_argument("--step-px", type=float, default=1.5, help="layer spacing in blur pixels")
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args(argv)
    pairs = list(args.layer or [])
    if args.image and args.depth:
        pairs.append((args.image, args.depth))
    if not pairs or bool(args.image) != bool(args.depth):
        parser.error("give --image with --depth, or one or more --layer IMAGE DEPTH")
    if args.focus_csv and not args.frames:
        parser.error("--focus-csv needs --frames")
    if (args.focus is None) == (args.focus_csv is None):
        parser.error("give --focus or --focus-csv")
    if args.frames:
        if args.frames[1] < args.frames[0]:
            parser.error("--frames needs FIRST no greater than LAST")
        if "#" not in args.out.name or any("#" not in image.name for image, _ in pairs):
            parser.error("--frames needs #### in the image and output names")
    try:
        frames = range(args.frames[0], args.frames[1] + 1) if args.frames else [None]
        focus = read_focus_csv(args.focus_csv) if args.focus_csv else dict.fromkeys(frames, args.focus)
        absent = [f for f in frames if f not in focus]
        if absent:
            raise ValueError(f"{args.focus_csv} has no row for frame {absent[0]}")
        for frame in frames:  # find a gap before spending time on the rest
            for path in (frame_path(p, frame) for pair in pairs for p in pair):
                if not path.is_file():
                    raise ValueError(f"no such file: {path}")
        for frame in frames:
            process([(frame_path(i, frame), frame_path(d, frame)) for i, d in pairs], focus[frame],
                    frame_path(args.out, frame), args)
    except (ValueError, OSError) as problem:
        print(f"error: {problem}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
