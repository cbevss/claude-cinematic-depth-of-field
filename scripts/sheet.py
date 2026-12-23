#!/usr/bin/env python3
"""Lay labelled images out on a grid (for aperture and bokeh comparisons).

    sheet.py --manifest renders/manifest.json --columns 2 --out comparison.jpg
    sheet.py --image a.png "sharp" --image b.png "defocused" --out pair.jpg

Needs Pillow.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path


def make_sheet(items, out: Path, columns: int = 2, max_width: int = 960) -> None:
    try:
        from PIL import Image, ImageDraw, ImageFont
    except ImportError:
        raise SystemExit("error: this needs Pillow: python -m pip install pillow") from None
    images = [Image.open(path).convert("RGB") for path, _ in items]
    columns = min(columns, len(images))
    cell_w = min(images[0].width, max_width // columns)
    cell_h = round(images[0].height * cell_w / images[0].width)
    rows = (len(images) + columns - 1) // columns
    sheet = Image.new("RGB", (cell_w * columns, cell_h * rows), (0, 0, 0))
    draw = ImageDraw.Draw(sheet)
    font = ImageFont.load_default(size=15)
    for i, (image, (_, label)) in enumerate(zip(images, items)):
        x, y = (i % columns) * cell_w, (i // columns) * cell_h
        sheet.paste(image.resize((cell_w, cell_h), Image.LANCZOS), (x, y))
        box = draw.textbbox((x + 8, y + 6), label, font=font)
        draw.rectangle((box[0] - 4, box[1] - 3, box[2] + 4, box[3] + 3), fill=(0, 0, 0))
        draw.text((x + 8, y + 6), label, fill=(255, 255, 255), font=font)
    out.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(out, quality=90)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--manifest", type=Path)
    parser.add_argument("--image", nargs=2, action="append", metavar=("FILE", "LABEL"))
    parser.add_argument("--columns", type=int, default=2)
    parser.add_argument("--max-width", type=int, default=960)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args(argv)
    items = [(Path(p), label) for p, label in args.image or []]
    if args.manifest:
        data = json.loads(args.manifest.read_text(encoding="utf-8"))
        items += [(args.manifest.parent / e["file"], e["label"]) for e in data["images"]]
    if not items:
        parser.error("give --manifest or --image")
    make_sheet(items, args.out, args.columns, args.max_width)
    print(f"wrote {args.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
