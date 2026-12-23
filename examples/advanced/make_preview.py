#!/usr/bin/env python3
"""Put a focus graph under the rendered frames and write an animated preview.

    python make_preview.py --frames out/frames --out rack_focus.webp
"""
import argparse
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
import rack_focus  # noqa: E402

GRAPH = 90


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--frames", type=Path, required=True)
    parser.add_argument("--plan", type=Path, default=ROOT / "templates" / "rack-focus-plan.json")
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    plan = rack_focus.load_plan(args.plan)
    rows = rack_focus.evaluate(plan)["frames"]
    font = ImageFont.load_default(size=13)
    worst = max(max(r["blur_px"].values()) for r in rows)
    colours = {"bottle": (255, 190, 90), "carton": (90, 200, 220)}
    out = []
    for i, row in enumerate(rows):
        frame = Image.open(args.frames / f"frame_{row['frame']:03d}.png").convert("RGB")
        w, h = frame.size
        canvas = Image.new("RGB", (w, h + GRAPH), (16, 16, 18))
        canvas.paste(frame, (0, 0))
        draw = ImageDraw.Draw(canvas)

        def xy(index, blur):
            return 8 + (w - 16) * index / (len(rows) - 1), h + GRAPH - 8 - (GRAPH - 30) * blur / worst

        for name, colour in colours.items():
            draw.line([xy(k, r["blur_px"][name]) for k, r in enumerate(rows)], fill=colour, width=2)
        draw.line([(xy(i, 0)[0], h + 24), (xy(i, 0)[0], h + GRAPH - 6)], fill=(230, 230, 230))
        draw.text((8, h + 5), f"frame {row['frame']:02d}  focus {row['focus_m']:.3f} m   blur px:",
                  fill=(230, 230, 230), font=font)
        x = 290
        for name, colour in colours.items():
            draw.text((x, h + 5), f"{name} {row['blur_px'][name]:4.1f}", fill=colour, font=font)
            x += 95
        out.append(canvas)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    out[0].save(args.out, save_all=True, append_images=out[1:], duration=round(1000 / plan["fps"]),
                loop=0, quality=72, method=6)
    print(f"wrote {args.out} ({args.out.stat().st_size / 1024:.0f} kB, {len(out)} frames)")


if __name__ == "__main__":
    main()
