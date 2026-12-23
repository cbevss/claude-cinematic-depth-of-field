#!/usr/bin/env python3
"""Depth-of-field calculator: limits, blur sizes, f-number solver, lens matching.

Distances are metres, lens and sensor values millimetres. Distances are planar
depth along the lens axis, measured from the lens (the camera origin in CG).

Examples:
    dof_calc.py limits --focal 50 --fstop 2 --focus 3 --coc 0.025
    dof_calc.py blur --focal 85 --fstop 1.8 --focus 1.2 --at 0.9 1.5 inf --width-px 3840
    dof_calc.py solve --focal 100 --near 0.55 --far 0.57 --width-px 1920 --coc-px 2
    dof_calc.py table --focal 35 --fstop 2.8 --focus 1 2 3 5
    dof_calc.py match --focal 50 --fstop 2.8 --from full-frame --to super35
"""
from __future__ import annotations

import argparse
import json
import math
import sys

import dof_core as core


def distance(text: str) -> float:
    value = math.inf if text.lower() in ("inf", "infinity") else float(text)
    if not value > 0:
        raise argparse.ArgumentTypeError("distances must be greater than zero")
    return value


def add_sensor(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--sensor", choices=sorted(core.SENSORS), default="full-frame")
    parser.add_argument("--sensor-width", type=float, help="mm of sensor across the image width; overrides --sensor "
                        "(portrait or cropped frames use less than the full width)")
    parser.add_argument("--sensor-height", type=float, help="active height in mm; overrides --sensor")
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--coc", type=float, help="circle of confusion in mm")
    group.add_argument("--coc-px", type=float, help="circle of confusion in delivery pixels (needs --width-px)")
    group.add_argument("--coc-divisor", type=float, default=1500.0, help="CoC = sensor diagonal / this (default 1500)")
    parser.add_argument("--width-px", type=float, help="delivered image width across the sensor width")
    parser.add_argument("--model", choices=core.MODELS, default="thin",
                        help="thin: real lens (default); pinhole: Blender Cycles")
    parser.add_argument("--json", action="store_true", help="print JSON")


def sensor_and_coc(args: argparse.Namespace) -> tuple[float, float, float]:
    width, height = core.SENSORS[args.sensor]
    width, height = args.sensor_width or width, args.sensor_height or height
    if args.coc:
        return width, height, args.coc
    if args.coc_px:
        if not args.width_px:
            raise ValueError("--coc-px needs --width-px")
        return width, height, core.coc_from_pixels(args.coc_px, width, args.width_px)
    return width, height, core.coc_from_diagonal(width, height, args.coc_divisor)


def clean(value):
    """JSON has no infinity: write the string 'inf'."""
    if isinstance(value, float):
        return "inf" if math.isinf(value) else round(value, 6)
    if isinstance(value, dict):
        return {k: clean(v) for k, v in value.items()}
    if isinstance(value, list):
        return [clean(v) for v in value]
    return value


def metres(value) -> str:
    return "inf" if math.isinf(value) else f"{value:.3f}"


def limits_row(args, focal, fstop, focus, coc) -> dict:
    near, far = core.limits_m(focal, fstop, coc, focus, args.model)
    return {"focus_m": focus, "near_m": near, "far_m": far, "total_m": far - near,
            "in_front_m": focus - near, "behind_m": far - focus}


def cmd_limits(args) -> dict:
    width, _, coc = sensor_and_coc(args)
    out = {"coc_mm": coc, "hyperfocal_m": core.hyperfocal_m(args.focal, args.fstop, coc),
           **limits_row(args, args.focal, args.fstop, args.focus, coc)}
    airy = core.airy_diameter_mm(args.fstop)
    out["airy_disc_mm"] = airy
    out["diffraction_exceeds_coc"] = airy > coc
    out["background_blur_mm"] = core.blur_mm(args.focal, args.fstop, args.focus, math.inf, args.model)
    out["background_blur_percent_of_width"] = 100 * out["background_blur_mm"] / width
    if args.width_px:
        out["background_blur_px"] = core.mm_to_px(out["background_blur_mm"], width, args.width_px)
    return out


def cmd_blur(args) -> dict:
    width, _, coc = sensor_and_coc(args)
    rows = []
    for at in args.at:
        size = core.blur_mm(args.focal, args.fstop, args.focus, at, args.model)
        row = {"object_m": at, "blur_mm": size, "percent_of_width": 100 * size / width,
               "within_coc": size <= coc * (1 + 1e-9)}
        if args.width_px:
            row["blur_px"] = core.mm_to_px(size, width, args.width_px)
        rows.append(row)
    return {"coc_mm": coc, "focus_m": args.focus, "objects": rows}


def cmd_table(args) -> dict:
    _, _, coc = sensor_and_coc(args)
    return {"coc_mm": coc, "hyperfocal_m": core.hyperfocal_m(args.focal, args.fstop, coc),
            "rows": [limits_row(args, args.focal, args.fstop, s, coc) for s in args.focus]}


def cmd_solve(args) -> dict:
    _, _, coc = sensor_and_coc(args)
    focus, fstop = core.focus_and_fstop_for_range(args.focal, coc, args.near, args.far)
    if args.model == "pinhole":
        fstop = core.pinhole_fstop_for_thin_lens(args.focal, fstop, focus)
    return {"coc_mm": coc, "focus_m": focus, "widest_fstop": fstop,
            "airy_disc_mm": core.airy_diameter_mm(fstop),
            "diffraction_exceeds_coc": core.airy_diameter_mm(fstop) > coc}


def cmd_match(args) -> dict:
    a, b = core.SENSORS[args.from_sensor][0], core.SENSORS[args.to_sensor][0]
    focal, fstop = core.equivalent_lens(args.focal, args.fstop, a, b)
    return {"from": args.from_sensor, "to": args.to_sensor, "focal_mm": focal, "fstop": fstop,
            "note": "same horizontal framing and near-identical blur at the same camera position"}


def render(command: str, data: dict) -> str:
    if command == "table":
        lines = [f"CoC {data['coc_mm']:.4f} mm, hyperfocal {metres(data['hyperfocal_m'])} m",
                 f"{'focus m':>9} {'near m':>9} {'far m':>9} {'total m':>9}"]
        lines += [f"{metres(r['focus_m']):>9} {metres(r['near_m']):>9} {metres(r['far_m']):>9} "
                  f"{metres(r['total_m']):>9}" for r in data["rows"]]
        return "\n".join(lines)
    if command == "blur":
        lines = [f"CoC {data['coc_mm']:.4f} mm, focus {metres(data['focus_m'])} m",
                 f"{'object m':>9} {'blur mm':>9} {'% width':>8} {'px':>8}  sharp"]
        for r in data["objects"]:
            px = f"{r['blur_px']:8.1f}" if "blur_px" in r else f"{'-':>8}"
            lines.append(f"{metres(r['object_m']):>9} {r['blur_mm']:9.3f} {r['percent_of_width']:8.2f} "
                         f"{px}  {'yes' if r['within_coc'] else 'no'}")
        return "\n".join(lines)
    lines = []
    for key, value in data.items():
        if isinstance(value, float):
            value = metres(value) if key.endswith("_m") else f"{value:.4g}"
        lines.append(f"{key:32} {value}")
    return "\n".join(lines)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="command", required=True)
    for name, help_ in (("limits", "near, far, hyperfocal and background blur"),
                        ("blur", "blur disc size for objects at given distances"),
                        ("table", "near and far for several focus distances")):
        p = sub.add_parser(name, help=help_)
        p.add_argument("--focal", type=float, required=True, help="focal length in mm")
        p.add_argument("--fstop", type=float, required=True, help="f-number (not T-stop)")
        p.add_argument("--focus", type=distance, required=True, nargs="+" if name == "table" else None,
                       help="focus distance in m")
        if name == "blur":
            p.add_argument("--at", type=distance, nargs="+", required=True, help="object distances in m or inf")
        add_sensor(p)
    p = sub.add_parser("solve", help="focus distance and widest f-number that hold a near-to-far range")
    p.add_argument("--focal", type=float, required=True)
    p.add_argument("--near", type=distance, required=True)
    p.add_argument("--far", type=distance, required=True)
    add_sensor(p)
    p = sub.add_parser("match", help="focal length and f-number with the same look on another sensor")
    p.add_argument("--focal", type=float, required=True)
    p.add_argument("--fstop", type=float, required=True)
    p.add_argument("--from", dest="from_sensor", choices=sorted(core.SENSORS), required=True)
    p.add_argument("--to", dest="to_sensor", choices=sorted(core.SENSORS), required=True)
    p.add_argument("--json", action="store_true")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    handler = {"limits": cmd_limits, "blur": cmd_blur, "table": cmd_table,
               "solve": cmd_solve, "match": cmd_match}[args.command]
    try:
        data = handler(args)
    except ValueError as problem:
        print(f"error: {problem}", file=sys.stderr)
        return 2
    print(json.dumps(clean(data), indent=2) if args.json else render(args.command, data))
    return 0


if __name__ == "__main__":
    sys.exit(main())
