# Workflows

## Contents

- Product shot in CG
- Two subjects that must both be sharp
- Rack focus
- Defocus in post from a depth pass
- Blender's compositor Defocus node
- Real time in Three.js
- Planning a live-action shot

## Product shot in CG

1. Build at real size (1 unit = 1 m). A bottle is about 0.1 to 0.3 units tall.
2. Set sensor width 36 mm, sensor fit horizontal, then lens (85 to 135 mm for pack shots).
3. Measure the planar depth of the front of the brand face, and of the furthest part that must read.
4. `dof_calc.py solve --focal 100 --near 0.55 --far 0.57 --coc-px 2 --width-px 1920 --model pinhole`. It returns the focus distance and the widest f-number for Cycles (0.560 m, f/8.5; leave out `--model` for a real lens: f/10.4). Depth is expensive: the same shot from 0.55 to 0.62 m would need f/33.
5. If that f-number is higher than f/11 on a real-world match, or the background is now too sharp: move the background back, reframe smaller, or render the product deep and defocus only the background layer.
6. In Blender:

```python
camera = bpy.context.scene.camera.data
camera.dof.use_dof = True
camera.dof.focus_object = None
camera.dof.focus_distance = 0.560   # metres, planar
camera.dof.aperture_fstop = 8.0
camera.dof.aperture_blades = 9      # 0 gives a perfect circle
```

7. Render a sheet of candidates with `blender_aperture_sheet.py` and choose from images.

Exit check: at 100 %, every letter of the brand face is crisp on the chosen frame.

## Two subjects that must both be sharp

1. Try the harmonic-mean focus with `solve`.
2. If the f-number is unacceptable, in this order: bring the subjects to similar depth (staging is free); use a shorter lens from the same position and accept smaller subjects; stop down and raise light; split focus by rendering two passes and compositing each sharp.
3. Never focus at the midpoint distance: more of the range falls behind focus than in front.

## Rack focus

1. Write the beat: what we look at first, what pulls us away, and on which frame the new subject must be sharp. Landing late is noticed.
2. Check there is something to see: `dof_calc.py blur` for the second target with focus on the first. Under about 6 px at 1920 the rack is invisible; open up, lengthen the lens or separate the targets.
3. Fill in `templates/rack-focus-plan.json`: targets, marks, eases, and `width_px` at delivery size (the template says 480, for the example render). `lens_mm` and `sensor_width_mm` must match the shot; for a 9:16 AUTO-fit camera with a 36 mm sensor write 20.25. A hold is two marks on one target.
4. `python rack_focus.py plan.json --csv focus.csv`. Read the warnings and the count of frames where nothing is sharp. A few such frames mid-pull are normal; a long run is a hole in the shot.
5. Bake onto the camera with `blender_rack_focus.py`. With `"object"` targets it follows moving subjects and cameras.
6. Watch it in motion. Adjust mark frames, not individual keys, and re-run.

Durations at 24 fps:

| Intent | Frames | Ease |
| --- | --- | --- |
| Reveal on a hit, urgency | 4 to 8 | `ease-out` |
| Standard attention shift | 10 to 24 | `ease-in-out` |
| Operator feel | 12 to 24 | `settle` |
| Slow discovery, mood | 30 to 48 | `ease-in-out` |

Motivate the pull with something on screen (a glance, a hand, a light, a sound) and start it on that cue.

## Defocus in post from a depth pass

1. Render with camera DoF off and the Depth pass on, to 32-bit multilayer EXR. In Blender 5.x set `image_settings.media_type = 'MULTI_LAYER_IMAGE'` before `file_format = 'OPEN_EXR_MULTILAYER'`.
2. `python defocus.py --image shot.exr --depth shot.exr --lens 85 --fstop 2 --focus 0.596 --out shot.png`. Add `--model pinhole` to match a Cycles shot, `--max-blur-px` above the largest blur (it warns when clipping).
3. Input must be scene-linear or plain sRGB. The script writes sRGB PNG (no view transform) or linear EXR. For AgX or ACES, write EXR and grade afterwards.
4. Where a soft foreground crosses the subject, render it as its own RGBA layer and pass `--layer back.exr back.exr --layer front.exr front.exr`, farthest first.
5. For a sequence put `####` in the names and add `--frames 1 36`. For a pull, plan it with `rack_focus.py --csv focus.csv` (use the same `model` in the plan) and replace `--focus` with `--focus-csv focus.csv`. Time one frame first: cost rises with frame size and blur diameter.
6. Compare one frame against a camera-DoF render before committing a sequence.

## Blender's compositor Defocus node

Run on 5.3.1. The compositor is a node group assigned to the scene:

```python
scene.view_layers[0].use_pass_z = True
tree = bpy.data.node_groups.new("comp", "CompositorNodeTree")
scene.compositing_node_group = tree
layers = tree.nodes.new("CompositorNodeRLayers")
blur = tree.nodes.new("CompositorNodeDefocus")
tree.interface.new_socket(name="Image", in_out="OUTPUT", socket_type="NodeSocketColor")
out = tree.nodes.new("NodeGroupOutput")
tree.links.new(layers.outputs["Image"], blur.inputs["Image"])
tree.links.new(layers.outputs["Depth"], blur.inputs["Z"])
tree.links.new(blur.outputs[0], out.inputs[0])
blur.use_zbuffer = True      # otherwise Z is read as a blur mask times z_scale
blur.f_stop = 2.0            # default 128: no visible blur
blur.blur_max = 200          # default 16 px radius: silently caps wide blur
```

The node takes focal length, sensor and focus distance from the scene camera and uses the thin-lens formula, so it blurs slightly more than Cycles near close focus. It is a gather filter: in our test a soft carton kept a hard outline against the bokeh behind it. Use it for gentle blur.

## Real time in Three.js

1. Work in metres. Set the camera from the lens: `camera.fov = verticalFovDegrees(85, 36, camera.aspect)`; call `updateProjectionMatrix()`.
2. Replace `RenderPass` with `LensDofPass` and finish with `OutputPass` so blur happens on linear HDR values.
3. Animate `pass.lens.focus` with the same reciprocal interpolation as `rack_focus.py`.
4. Budget: cost is samples x pixels. 200 taps is for stills and capture; for interactive use lower `samples` and `maxRadiusFraction` together, and measure on the target device.
5. See `examples/threejs/README.md`.

## Planning a live-action shot

1. Get the active sensor area for the recording mode, the lens, and the delivery width.
2. `dof_calc.py table` for the distances in the blocking, with `--coc 0.025` if the crew works from cinema tables.
3. Give the focus puller distances from the sensor mark. The script measures from the lens: add the lens-to-sensor length for close work.
4. Shoot a test at the chosen stop and view it at delivery size. Tables describe an ideal thin lens.
5. Breathing: primes and cine lenses differ; a zoom or stills lens may change framing visibly during a rack.
