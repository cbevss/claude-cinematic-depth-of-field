# Troubleshooting

| Symptom | Cause | Fix |
| --- | --- | --- |
| Blender render is entirely sharp | `use_dof` off; scene far too small; very high f-number | Enable; scale to metres; check with `dof_calc.py --model pinhole` |
| Everything is soft | `focus_distance` left at its 10 m default, or `focus_object` is something else | Set distance; clear the object |
| Focus is slightly behind the label | Target is the object's origin | Use a child empty on the surface, or `offset_m` in the plan |
| Keys on `focus_distance` have no effect | `focus_object` is set and overrides it | `dof.focus_object = None` |
| Viewport shows no blur | Not in camera view, or solid shading | View through the camera in rendered or material preview |
| Scene at scale 0.01 has no bokeh | Aperture is in metres regardless of unit scale | Scale objects and camera up |
| Depth pass is noisy or wrong at edges | Camera DoF or motion blur was on | Render sharp for post work |
| `no Z channel` from `defocus.py` | Depth pass not enabled, or a single-layer EXR | Enable `use_pass_z`, write multilayer |
| Post blur weaker than expected | `--max-blur-px` clipped it (a warning is printed) | Raise it; runtime grows with blur |
| Compositor result barely blurred | `f_stop` 128 or `blur_max` 16 left at defaults | Set both |
| Hard or bright outline after post defocus | Hidden background unavailable | Separate layers, or camera DoF |
| Three.js: black frame | Depth texture missing or `near` very small | Use the pass's own target; set `near` to 0.05 to 0.1 |
| Three.js: blur differs from the calculator | `camera.fov` not derived from lens and sensor, or scene not in metres | `verticalFovDegrees` |
| Three.js: bokeh is dim | Colour clamped before blur | HalfFloat targets, tone map in `OutputPass` |
| `postprocessing` focus off at frame edges | It uses distance to camera, not depth | Accept, or use a planar implementation |
| Highlights turn into dot rings | Too few taps | `samples` up, `maxRadiusFraction` down |
| Rack focus seems to do nothing | Destination already within c | `rack_focus.py` warns; open up or separate subjects |
| `blender_rack_focus.py` stops: camera and plan disagree | Lens or sensor width across the image differs, often a portrait render | Copy the printed values into the plan; `--set-lens` only if the framing may change |
| Blur in a 9:16 render is 1.8 times the prediction | 36 mm used as the width; AUTO fit shows 20.25 mm | `--sensor-width 20.25` |
| Rack jumps near the end | Interpolated in metres with a hand-made curve | Bake from the plan |
| `npm install` refuses three with postprocessing | three at 0.188 or newer is outside its peer range | Pin three 0.187.x |
