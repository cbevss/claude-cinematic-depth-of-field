<p align="center">
  <img src="assets/banner.svg" alt="Cinematic Depth of Field: Focus as a storytelling tool, with the optics to back it up" width="100%">
</p>

# Cinematic Depth of Field

> With this skill installed, Claude chooses aperture, lens and focus distance from numbers, plans focus pulls, and implements depth of field in Blender, Three.js or compositing.

[![Validate](https://github.com/cbevss/claude-cinematic-depth-of-field/actions/workflows/validate.yml/badge.svg)](https://github.com/cbevss/claude-cinematic-depth-of-field/actions/workflows/validate.yml)
[![Release](https://img.shields.io/github/v/release/cbevss/claude-cinematic-depth-of-field?sort=semver)](https://github.com/cbevss/claude-cinematic-depth-of-field/releases)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)
[![Agent Skills](https://img.shields.io/badge/Agent%20Skills-compatible-informational)](https://agentskills.io)
[![Claude Code](https://img.shields.io/badge/Claude%20Code-skill-8A63D2)](https://code.claude.com/docs/en/skills)

Focus decides what a viewer reads first. This skill covers the optics behind that choice, the judgement about how soft is soft enough, and tools that check a shot before and after it is rendered.

It records behaviour that is easy to get wrong: Cycles sizes its aperture in metres whatever the scene's unit scale and does not breathe; the compositor Defocus node defaults to no visible blur; the `postprocessing` library focuses on a sphere rather than a plane.

![A fragrance bottle and carton at f/1.4, f/2.8, f/5.6 and f/11](assets/previews/aperture_comparison.jpg)

Rendered by `scripts/blender_aperture_sheet.py` with the scene in `examples/product_scene.py` (Blender 5.3.1, Cycles CPU, 85 mm, focus 0.595 m), laid out by `scripts/sheet.py`.

## What it does

- Computes near and far limits, hyperfocal distance and blur disc size on the sensor and in delivery pixels.
- Solves for the focus distance and widest f-number that hold a required range.
- Plans rack focuses from marks, warns about pulls that will not read, and bakes them onto a Blender camera.
- Defocuses a sharp render or image sequence from its depth pass, with fixed or per-frame focus, using round, polygonal or oval apertures.
- Provides a Three.js depth-of-field pass driven by focal length and f-number.
- Gives acceptance criteria and a failure table for halos, bleed, dotted bokeh and missed focus.

## Use cases

- A pack shot where the logo must stay legible while the set falls away.
- A two-product reveal that racks from one to the other on a music hit.
- Matching CG depth of field to a plate shot on a known lens.
- Adding focus to an already rendered animation without re-rendering it.
- A product page in Three.js whose focus follows a configurator.
- Telling a director before the shoot that a macro setup will hold 3 mm, not the whole watch.

## Install

Requires [Claude Code](https://code.claude.com/docs/en/setup). The commands use the [`skills` CLI](https://github.com/vercel-labs/skills), which needs Node.js 22.20 or newer.

Every project on this machine:

```bash
npx skills add cbevss/claude-cinematic-depth-of-field --agent claude-code --global --yes
```

One project (run in the project root):

```bash
npx skills add cbevss/claude-cinematic-depth-of-field --agent claude-code --yes
```

Without Node.js, clone the repository into your skills folder under the skill's name:

```bash
git clone https://github.com/cbevss/claude-cinematic-depth-of-field.git ~/.claude/skills/cinematic-depth-of-field
```

On Windows PowerShell use `git clone https://github.com/cbevss/claude-cinematic-depth-of-field.git "$HOME\.claude\skills\cinematic-depth-of-field"`. For a single project, clone into `.claude/skills/cinematic-depth-of-field` inside it.

Start a new Claude Code session, or run `/reload-skills`, then type `/cinematic-depth-of-field`.

To update: `npx skills update cinematic-depth-of-field --global`. To remove: `npx skills remove cinematic-depth-of-field --global --agent claude-code`.

To install the whole collection, see [Cinematic Production Director](https://github.com/cbevss/claude-cinematic-production-director).

## Use

The skill loads when a request is about focus, or call it with `/cinematic-depth-of-field`.

```text
The bottle label in my Blender scene is soft at f/2. Keep the whole label sharp without losing the background blur.
Plan a rack from the watch face to the clasp that lands on frame 48 of a 24 fps shot.
What f-number holds a 6 cm deep product at 100 mm from 60 cm, delivered at 1080 wide?
Defocus this EXR sequence from its Z pass to match an 85 mm at f/1.8.
My Three.js bokeh looks like rings of dots. Fix it.
Make this aerial city render read as a miniature.
We shot on Super 35 at 35 mm f/2; give me CG camera settings with the same look on a 36 mm sensor.
```

## Example output

`scripts/rack_focus.py` on the bundled plan (blur in pixels of a 480 px wide preview; four times as many at 1920):

```text
hold frames    1-10    0.38 s  bottle -> bottle  worst blur 0.0 px
pull frames   10-23    0.54 s  bottle -> carton  destination starts 38.1 px soft, peak change 8.1 px/frame
hold frames   23-36    0.54 s  carton -> carton  worst blur 0.0 px
frames with no target sharp: 5 (12..16)
```

![Rack focus from bottle to carton with a blur graph](assets/previews/rack_focus.webp)

`examples/advanced/render_rack.py` and `make_preview.py`, Blender 5.3.1 Cycles CPU.

![Sharp render, post defocus and Cycles depth of field](assets/previews/defocus_vs_cycles.jpg)

`examples/intermediate`: `defocus.py` against a Cycles reference. Mean error 8.4 of 255, against 49.9 for the sharp render.

![Round, hexagonal, triangular and oval bokeh](assets/previews/bokeh_shapes.jpg)

`scripts/blender_aperture_sheet.py --shapes`, Blender 5.3.1.

![Three.js sharp, lens pass, BokehPass and postprocessing](assets/previews/threejs_comparison.jpg)

`examples/threejs` (three 0.187.0, postprocessing 6.39.6, headless Chrome with SwiftShader).

## Compatibility

| Component | Status |
| --- | --- |
| Python scripts on 3.13, Windows 11 | Tested |
| Blender 5.3.1 camera scripts and compositor snippet | Tested |
| Blender 4.2 LTS | Documented, not tested |
| EEVEE depth of field | Documented, not tested |
| three 0.187.0 and postprocessing 6.39.6, software WebGL | Tested |
| Physical GPUs, mobile browsers, WebGPU `dof()` node | Documented, not tested |

Details are in [references/compatibility.md](references/compatibility.md).

## Requirements

To use the guidance: Claude Code.

To run the scripts:

- Calculator and planner: Python 3.10 or newer (run here on 3.13).
- `defocus.py`: NumPy, SciPy, Pillow; OpenEXR for `.exr`.
- `sheet.py` and the preview script: Pillow.
- Blender scripts: Blender 5.x (run here on 5.3.1).
- Three.js example: Node.js, Google Chrome, and the packages pinned in `examples/threejs/package.json`.

## Repository structure

```text
SKILL.md                 instructions Claude follows
references/              optics, workflows, advanced techniques, compatibility, QC, sources
scripts/
  dof_core.py            optics maths
  dof_calc.py            calculator command line
  rack_focus.py          focus plan checker
  blender_rack_focus.py  bake a plan onto a camera
  blender_aperture_sheet.py  render apertures or bokeh shapes
  sheet.py               labelled image grid
  defocus.py             depth-pass defocus
  validate.py            repository checks
examples/                basic, intermediate, advanced, threejs, shared scene
templates/               rack-focus plan and JSON Schema
tests/                   pytest suite
assets/                  banner and previews
```

## Testing and validation

```bash
python -m pip install -r tests/requirements.txt
python scripts/validate.py
python -m pytest tests -q
```

The tests check the optics against values printed in ZEISS's Supreme Prime depth-of-field tables, the planner, the defocus behaviour (energy, edges, aperture shape), command lines and the template. One test keys a plan in Blender (set `DOF_BLENDER` or put `blender` on PATH) and one runs the JavaScript formula in Node; each is skipped when its tool is missing. CI runs the validator and the tests on Ubuntu without Blender.

Local result: 57 passed, 0 failed, 0 skipped (Python 3.13, Blender 5.3.1, Node 26), validator clean. The Blender renders and the Three.js capture are run by hand, not by the test suite.

## Troubleshooting

- Nothing blurs in Blender: check `use_dof`, and that the scene is built in metres.
- Focus keys ignored: clear `camera.data.dof.focus_object`.
- Halos after post defocus: render foreground and background as separate layers.
- `npm install` fails on peer ranges: keep three at 0.187.x with postprocessing 6.39.6.

More in [references/troubleshooting.md](references/troubleshooting.md).

## FAQ

**Why is my CG blur different from a depth-of-field app?** Check the circle of confusion, whether the app measures from the sensor, and near close focus the lack of breathing in Cycles.

**Which circle of confusion should I use?** The one your delivery implies. For screen work, a blur limit in pixels.

**Does a longer lens give shallower depth of field?** Not at the same subject size and f-number. It gives a larger background blur.

**Can post defocus replace camera depth of field?** For moderate blur over simple edges, yes. Not where the picture needs to show what is behind a foreground object.

## Known limitations

- Ideal thin-lens optics: no aberrations, field curvature, optical vignetting or lens-specific breathing.
- Distances are planar depths from the lens; printed tables measure from the sensor.
- `defocus.py` cannot recover hidden surfaces and is slow for very large blur radii on large frames.
- The Three.js pass handles opaque geometry with a perspective camera, and was only run on software WebGL.
- Perception thresholds in the references are working heuristics, not research results.

## Related skills

- [cinematic-camera-movement](https://github.com/cbevss/claude-cinematic-camera-movement): choosing and building camera moves.
- [blender-camera-rigging](https://github.com/cbevss/claude-blender-camera-rigging): rigs, constraints and focus target empties.
- [cinematic-motion-blur](https://github.com/cbevss/claude-cinematic-motion-blur): shutter angle and motion blur.
- [blender-cycles-rendering](https://github.com/cbevss/claude-blender-cycles-rendering): sampling, denoising and passes.
- [video-compositing](https://github.com/cbevss/claude-video-compositing): alpha, linear light and matte work.

All skills are listed in [Cinematic Production Director](https://github.com/cbevss/claude-cinematic-production-director).

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md).

If this skill saves you time, a star helps other people find it.

## License

[MIT](LICENSE). The repository bundles no third-party assets. Three.js (MIT), postprocessing (Zlib) and playwright-core (Apache-2.0) are installed by npm and not redistributed here.
