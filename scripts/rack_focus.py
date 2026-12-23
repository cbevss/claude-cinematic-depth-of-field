#!/usr/bin/env python3
"""Plan a rack focus from marks and check it before anything is rendered.

A plan is JSON (see templates/rack-focus-plan.schema.json):

    {"fps": 24, "lens_mm": 85, "fstop": 2.0, "sensor_width_mm": 36,
     "width_px": 1920, "coc_px": 2,
     "targets": {"cap": {"distance_m": 0.62, "object": "Cap"}, ...},
     "marks": [{"frame": 1, "target": "cap"},
               {"frame": 12, "target": "cap"},
               {"frame": 26, "target": "label", "ease": "ease-in-out"}]}

Each mark says where focus is on that frame. The pull between two marks is
interpolated in 1/distance using the ease of the later mark. Two consecutive
marks on the same target are a hold.

The report lists every pull and hold, flags soft holds, abrupt pulls and frames
where nothing listed is sharp. Exit status 1 means at least one warning.
"""
from __future__ import annotations

import argparse
import csv
import json
import math
import sys
from pathlib import Path

import dof_core as core


def load_plan(path: Path) -> dict:
    try:
        plan = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as problem:
        raise ValueError(f"cannot read plan {path}: {problem}") from None
    check_plan(plan)
    return plan


def check_plan(plan: dict) -> None:
    for key in ("fps", "lens_mm", "fstop", "sensor_width_mm", "width_px", "targets", "marks"):
        if key not in plan:
            raise ValueError(f"plan is missing '{key}'")
    for key in ("fps", "lens_mm", "fstop", "sensor_width_mm", "width_px"):
        if not isinstance(plan[key], (int, float)) or plan[key] <= 0:
            raise ValueError(f"'{key}' must be a positive number")
    if not plan["targets"]:
        raise ValueError("'targets' is empty")
    for name, target in plan["targets"].items():
        if not isinstance(target.get("distance_m"), (int, float)) and not target.get("object"):
            raise ValueError(f"target '{name}' needs 'distance_m' or 'object'")
    marks = plan["marks"]
    if not marks:
        raise ValueError("'marks' is empty")
    frames = [m.get("frame") for m in marks]
    if any(not isinstance(f, int) for f in frames) or frames != sorted(set(frames)):
        raise ValueError("mark frames must be integers in strictly increasing order")
    for mark in marks:
        if mark.get("target") not in plan["targets"]:
            raise ValueError(f"mark at frame {mark['frame']} names unknown target {mark.get('target')!r}")
        if mark.get("ease", "ease-in-out") not in core.EASES:
            raise ValueError(f"mark at frame {mark['frame']}: ease must be one of {core.EASES}")


def static_distances(plan: dict, frame: int) -> dict[str, float]:
    out = {}
    for name, target in plan["targets"].items():
        if "distance_m" not in target:
            raise ValueError(f"target '{name}' has no distance_m; run this plan through blender_rack_focus.py")
        out[name] = float(target["distance_m"])
    return out


def focus_at(plan: dict, frame: int, distances: dict[str, float]) -> float:
    """Focus distance on a frame, given each target's distance on that frame."""
    marks = plan["marks"]
    if frame <= marks[0]["frame"]:
        return distances[marks[0]["target"]]
    for a, b in zip(marks, marks[1:]):
        if a["frame"] <= frame <= b["frame"]:
            t = (frame - a["frame"]) / (b["frame"] - a["frame"])
            progress = core.ease(b.get("ease", "ease-in-out"), t, plan.get("overshoot", 0.04))
            return core.interpolate_focus_m(distances[a["target"]], distances[b["target"]], progress)
    return distances[marks[-1]["target"]]


def evaluate(plan: dict, distances_for=static_distances) -> dict:
    """Per-frame focus and blur, segment summary and warnings."""
    check_plan(plan)
    marks = plan["marks"]
    lens, fstop = plan["lens_mm"], plan["fstop"]
    model = plan.get("model", "thin")
    coc_px = plan.get("coc_px", 2.0)
    frames = []
    for frame in range(marks[0]["frame"], marks[-1]["frame"] + 1):
        distances = distances_for(plan, frame)
        focus = focus_at(plan, frame, distances)
        blur = {name: core.mm_to_px(core.blur_mm(lens, fstop, focus, d, model),
                                    plan["sensor_width_mm"], plan["width_px"])
                for name, d in distances.items()}
        frames.append({"frame": frame, "focus_m": focus, "blur_px": blur})

    by_frame = {f["frame"]: f for f in frames}
    segments, warnings = [], []
    for a, b in zip(marks, marks[1:]):
        span = b["frame"] - a["frame"]
        hold = a["target"] == b["target"]
        inside = [by_frame[f] for f in range(a["frame"], b["frame"] + 1)]
        segment = {"from_frame": a["frame"], "to_frame": b["frame"], "seconds": span / plan["fps"],
                   "type": "hold" if hold else "pull", "from": a["target"], "to": b["target"]}
        if hold:
            worst = max(f["blur_px"][a["target"]] for f in inside)
            segment["worst_blur_px"] = worst
            if worst > coc_px:
                warnings.append(f"hold on '{a['target']}' from frame {a['frame']} reaches {worst:.1f} px "
                                f"of blur (limit {coc_px}); follow it or stop down")
        else:
            steps = [abs(y["blur_px"][b["target"]] - x["blur_px"][b["target"]])
                     for x, y in zip(inside, inside[1:])]
            segment["start_blur_px"] = inside[0]["blur_px"][b["target"]]
            segment["peak_change_px_per_frame"] = max(steps)
            if span / plan["fps"] < 0.25 and b.get("ease") != "linear":
                warnings.append(f"pull to '{b['target']}' lasts {span / plan['fps']:.2f} s: it reads as a "
                                "snap; keep it only if that is intended")
            if span / plan["fps"] > 2.0:
                warnings.append(f"pull to '{b['target']}' lasts {span / plan['fps']:.1f} s: the frame is "
                                "soft for a long time; shorten it or give the eye something on the way")
            if segment["start_blur_px"] <= coc_px:
                warnings.append(f"pull from '{a['target']}' to '{b['target']}': the destination is already "
                                "sharp, so the audience will not see a rack; open up or move targets apart")
        segments.append(segment)

    soft = [f["frame"] for f in frames if min(f["blur_px"].values()) > coc_px]
    return {"frames": frames, "segments": segments, "warnings": warnings,
            "frames_with_no_target_sharp": soft}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("plan", type=Path)
    parser.add_argument("--csv", type=Path, help="write per-frame focus and blur values")
    parser.add_argument("--json", action="store_true", help="print the full report as JSON")
    args = parser.parse_args(argv)
    try:
        report = evaluate(load_plan(args.plan))
    except ValueError as problem:
        print(f"error: {problem}", file=sys.stderr)
        return 2
    if args.csv:
        names = list(report["frames"][0]["blur_px"])
        args.csv.parent.mkdir(parents=True, exist_ok=True)
        with args.csv.open("w", newline="", encoding="utf-8") as handle:
            writer = csv.writer(handle)
            writer.writerow(["frame", "focus_m", *[f"blur_px_{n}" for n in names]])
            for f in report["frames"]:
                writer.writerow([f["frame"], f"{f['focus_m']:.5f}", *[f"{f['blur_px'][n]:.2f}" for n in names]])
    if args.json:
        print(json.dumps(report, indent=2, allow_nan=False, default=str))
    else:
        for s in report["segments"]:
            extra = (f"worst blur {s['worst_blur_px']:.1f} px" if s["type"] == "hold" else
                     f"destination starts {s['start_blur_px']:.1f} px soft, peak change "
                     f"{s['peak_change_px_per_frame']:.1f} px/frame")
            print(f"{s['type']:4} frames {s['from_frame']:4}-{s['to_frame']:<4} {s['seconds']:5.2f} s  "
                  f"{s['from']} -> {s['to']}  {extra}")
        soft = report["frames_with_no_target_sharp"]
        print(f"frames with no target sharp: {len(soft)}" + (f" ({soft[0]}..{soft[-1]})" if soft else ""))
        for w in report["warnings"]:
            print(f"warning: {w}")
    return 1 if report["warnings"] else 0


if __name__ == "__main__":
    sys.exit(main())
