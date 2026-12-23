# Advanced: a planned rack focus, bottle to carton

Demonstrates: a mark-based plan (`templates/rack-focus-plan.json`), baked onto the camera with targets measured from the scene, corrected for Cycles' lack of breathing, verified frame by frame, and previewed with a blur graph. 36 frames at 24 fps: hold on the bottle, a 13-frame pull with overshoot and settle, hold on the carton. Run from this folder.

```bash
python ../../scripts/rack_focus.py ../../templates/rack-focus-plan.json
blender -b -t 4 --python-exit-code 1 --python render_rack.py -- --out out/frames
python make_preview.py --frames out/frames --out out/rack_focus.webp
```

Add `--resume` after `--out` to continue an interrupted render.

Planner output:

```text
hold frames    1-10    0.38 s  bottle -> bottle  worst blur 0.0 px
pull frames   10-23    0.54 s  bottle -> carton  destination starts 38.1 px soft, peak change 8.1 px/frame
hold frames   23-36    0.54 s  carton -> carton  worst blur 0.0 px
frames with no target sharp: 5 (12..16)
```

![Rack focus with blur graph](../../assets/previews/rack_focus.webp)

The planner's figures use the distances written in the plan; in Blender the targets are measured on every frame.

Status: Tested (Blender 5.3.1 Cycles CPU, 480x270, 64 samples).
