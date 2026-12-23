---
name: cinematic-depth-of-field
description: "Control focus and bokeh: depth-of-field and hyperfocal maths, aperture choice, rack focus timing, Blender camera DoF, Three.js DoF, defocus from a depth pass. Use for soft subjects, everything sharp, miniature look, bad bokeh, halos or a focus pull. Not for camera moves (cinematic-camera-movement), rigs (blender-camera-rigging) or motion blur (cinematic-motion-blur)."
license: MIT
compatibility: "Calculator and planner: Python 3.10+. defocus.py: NumPy, SciPy, Pillow; OpenEXR for EXR. Blender scripts: tested on 5.3.1. Three.js example: Node, Chrome, three 0.187."
metadata:
  author: cbevss
  version: "1.0.0"
  collection: cinematic-production-skills
  category: cinematography-optics
---

# Cinematic Depth of Field

Focus says where to look. Decide what the viewer must read, what may only be recognised and what should dissolve; then choose lens values that produce exactly that, and prove it with numbers before rendering. Never pick an f-number by habit.

## Settle first

Inspect before asking: camera lens, sensor width and fit, output resolution, subject distances (measure them in the scene), whether 1 scene unit is 1 m, the renderer, and whether a depth pass exists.

Ask only what changes the answer:

1. What must be sharp on each beat, and is anything (a logo, a price, legal text) required to stay legible?
2. Where is it delivered (width in pixels, phone or large screen)?
3. Real camera, CG render, real-time, or post on an existing image?

## Choose the approach

| Need | Use | Avoid |
| --- | --- | --- |
| Offline render, final quality | Camera DoF in Cycles | Post defocus across hairline or glass edges |
| Art-direct focus after rendering | Sharp render plus depth, `scripts/defocus.py` | Gaussian blur driven by a mask |
| Wide blur over complex silhouettes | Camera DoF, or render layers and defocus each | Single-view post defocus |
| Real-time, lens values must hold | `examples/threejs/lens-dof-pass.js` | Fitting `BokehPass` numbers by eye |
| Real-time, stylised soft background | `postprocessing` `DepthOfFieldEffect` | Calling its settings an f-number |
| Planning a live-action shot | `scripts/dof_calc.py` plus a camera test | Trusting a table for a pixel-peeped 8K frame |

## Core numbers

Thin lens, f focal length, N f-number, s focus distance, d object distance, c circle of confusion.

- Blur disc on sensor: `b = f^2 / (N (s - f)) * |1 - s/d|`. Behind focus it tops out at `f^2 / (N (s - f))`.
- Hyperfocal: `H = f^2 / (N c) + f`. Focus there and H/2 to infinity is within c.
- Near `s (H - f) / (H + s - 2f)`, far `s (H - f) / (H - s)` (infinite when s >= H).
- Widest aperture that holds near n to far F: focus at `2nF / (n + F)`, not the midpoint.
- Same subject size in frame and same N: depth of field is nearly the same at any focal length, but background blur grows with focal length (`b_inf = f * magnification / N`). Long lens for a dissolved background, short lens for a readable one.
- Circle of confusion is a viewing decision. Sensor diagonal / 1500 (0.029 mm full frame) is the stills habit; cinema lens tables use 0.025 mm; for digital delivery say "at most 2 px at 1920" and use `--coc-px 2 --width-px 1920`.

## Workflow

1. **State the focus intent per beat** in one line each (subject, sharp range, what stays recognisable). Exit: every shot names one primary subject.
2. **Measure distances** as planar depth along the lens axis, to the surface that must be sharp (the label, the near eye), not the object origin. Exit: a distance per target.
3. **Solve the lens values.** `dof_calc.py solve` for what must be sharp, then `dof_calc.py blur` for what must be soft. If both cannot be met, change distances (move subject from background) or focal length before changing N. Exit: blur in delivery pixels for every target.
4. **Check against perception.** Background blur under about 0.3 % of width reads as merely soft focus; 1 to 3 % separates; above 5 % is abstraction. These are working heuristics: judge the frame. Exit: a still at delivery size.
5. **Plan focus changes** as marks in a JSON plan with `width_px` set to the delivery width (the template holds 480 for its small preview), and run `rack_focus.py`. Exit: no warnings, or each accepted in writing.
6. **Implement** (Blender, Three.js or post) using the rules below.
7. **Review at 100 % and at delivery size, in motion**, against `references/quality-control.md`.

## Rules and reasons

- **1 Blender unit is 1 m for blur.** Cycles sizes the aperture as focal length / (2 N) in metres whatever the unit scale says; a scene built at 1 unit = 1 cm blurs 100 times too little. Scale the scene, do not fake the f-number silently.
- **Know the sensor width that spans the frame.** Every pixel figure depends on it. A 36 mm Blender sensor with `sensor_fit` AUTO covers the longer side, so a 9:16 render shows only 36 x 9/16 = 20.25 mm across: pass `--sensor-width 20.25`. A 9:16 crop from a horizontal 36 x 24 frame is 13.5 mm wide.
- **Cycles does not breathe.** It matches `b = f^2 / (N s) * |1 - s/d|`, so near close focus a real lens blurs s/(s - f) times more (33 % at 100 mm, 0.4 m). To match a plate or a lens table, give Cycles `N (s - f) / s`.
- **`focus_object` overrides `focus_distance`.** Clear it before keying distance. It measures planar depth along the view axis, to the object's origin.
- **Depth for post must be rendered with camera DoF off,** and is not anti-aliased. Use the sharp render; supersample if edges stair-step.
- **Defocus in linear light.** Blurring display-encoded pixels turns bright points into dull grey smudges instead of discs.
- **The compositor Defocus node has its own f-stop** (default 128, meaning sharp) and a `blur_max` radius that defaults to 16 px, which silently caps wide blur.
- **Interpolate a focus pull in 1/distance.** Blur is linear in 1/d, so a pull that is linear in metres rushes the near end and crawls at the far end.
- **Rack only if the destination starts visibly soft.** Otherwise nothing appears to happen.
- **Arrive with the beat.** 0.4 to 1 s is a comfortable range for a readable pull; under 0.25 s is a snap; over 2 s leaves the frame soft unless that is the point. A small overshoot and settle (`"ease": "settle"`) reads as a human operator; omit it for precise product work.
- **Shallow focus on a wide view reads as a miniature.** Large blur with a subject several metres wide is something lenses rarely produce, so viewers infer a small model.
- **Diffraction limits stopping down.** Airy disc diameter is about 0.00134 N mm (550 nm); at f/22 it is 0.03 mm and softens the whole real image. Renderers without wave optics do not show this.
- **Product text outranks mood.** If a label must be read, its whole depth sits inside c for the hold, or it is composited sharp.

## Failure, cause, fix

| Failure | Cause | Fix |
| --- | --- | --- |
| Nothing blurs in Blender | `use_dof` off, or scene built smaller than 1 unit = 1 m | Enable; check real dimensions |
| Subject soft though focus is "on it" | Focus on object origin (centre), or `focus_object` still set | Target the front surface; clear the object |
| Sharp halo round a soft foreground | Single-view post defocus | Camera DoF, or separate layers (`--layer`) |
| Background colour bleeds over sharp edge | Gather blur without depth rejection | Depth-aware pass; see `references/advanced-techniques.md` |
| Bokeh discs break into dots | Too few taps for the radius | More samples, mip prefilter, or smaller max blur |
| Bokeh is dull grey | Blurred after tone mapping or in sRGB | Blur HDR linear, tone map after |
| Blur changes when resolution changes | Radius set in pixels or arbitrary UV | Derive from sensor millimetres |
| Rack looks mechanical | Linear keys in metres | Reciprocal interpolation with ease |
| Frame "breathes" wrongly against plate | Real lens changes field of view with focus | Animate focal length to match the plate |

## Acceptance criteria

- Primary subject's blur is at most c (stated in delivery pixels) on every frame it must be read.
- Every focus target and f-number is recorded with its distance; numbers come from the calculator or the scene, not guesses.
- Pulls start and end on the planned frames; keyed values equal the plan.
- No halo, bleed or dotted bokeh visible at 100 % on the delivered frame.
- Cycles noise in blurred areas is not visible in motion at delivery size.

## Scripts

Distances in metres, lens values in millimetres.

```bash
python "${CLAUDE_SKILL_DIR}/scripts/dof_calc.py" limits --focal 85 --fstop 2.8 --focus 0.9 --coc-px 2 --width-px 1920
python "${CLAUDE_SKILL_DIR}/scripts/dof_calc.py" blur --focal 85 --fstop 2.8 --focus 0.9 --at 1.2 inf --width-px 1920
python "${CLAUDE_SKILL_DIR}/scripts/dof_calc.py" solve --focal 85 --near 0.87 --far 0.93 --coc-px 2 --width-px 1920
python "${CLAUDE_SKILL_DIR}/scripts/rack_focus.py" plan.json --csv focus.csv
python "${CLAUDE_SKILL_DIR}/scripts/defocus.py" --image sharp.exr --depth sharp.exr --lens 85 --fstop 2 --focus 0.6 --out out.png
python "${CLAUDE_SKILL_DIR}/scripts/defocus.py" --image s_####.exr --depth s_####.exr --frames 1 36 --focus-csv focus.csv --lens 85 --fstop 2 --model pinhole --out d_####.exr
blender -b shot.blend -t 4 --python-exit-code 1 --python "${CLAUDE_SKILL_DIR}/scripts/blender_rack_focus.py" -- --plan plan.json --save racked.blend
blender -b shot.blend -t 4 --python-exit-code 1 --python "${CLAUDE_SKILL_DIR}/scripts/blender_aperture_sheet.py" -- --fstops 1.4 2.8 5.6 --focus 0.6 --out sheet_dir
python "${CLAUDE_SKILL_DIR}/scripts/sheet.py" --manifest sheet_dir/manifest.json --out sheet.jpg
```

`dof_calc.py` also has `table` and `match` (same look on another sensor); `solve --model pinhole` returns the f-number to type into Cycles. `dof_core.py` is the importable maths. The rack script stops if the plan's lens or sensor width disagrees with the camera (`--set-lens` overrides the camera). Add `--match-real-lens` to give Cycles real-lens blur sizes; add `--model pinhole` to `defocus.py` to match Cycles.

## Read when

| Path | Open when |
| --- | --- |
| `references/fundamentals.md` | Choosing c, f-number, focal length or sensor; needing tables or derivations |
| `references/workflows.md` | Running a product, dialogue, rack, post or real-time job step by step |
| `references/advanced-techniques.md` | Bokeh design, edge artefacts, deep focus tricks, matching live plates |
| `references/compatibility.md` | Another Blender, three.js or library version |
| `references/troubleshooting.md` | A result looks wrong |
| `references/quality-control.md` | Before sign-off |
| `references/sources.md` | A claim needs its source |
| `templates/rack-focus-plan.json` | Writing a focus plan (schema beside it) |
| `examples/intermediate/README.md` | Defocusing a render in post |
| `examples/advanced/README.md` | Animating a rack focus in Blender |
| `examples/threejs/README.md` | Adding depth of field to a Three.js scene |

## Related skills

Camera motion and parallax: `cinematic-camera-movement`. Constraint rigs and focus empties: `blender-camera-rigging`. Shutter and motion blur: `cinematic-motion-blur`. Sampling and denoising: `blender-cycles-rendering`. Alpha, linear compositing and Cryptomatte: `video-compositing`. If a neighbour is not installed, say the topic is outside this skill, apply only the basics needed to keep focus correct, and continue.
