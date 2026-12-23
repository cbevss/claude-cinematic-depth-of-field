# Advanced techniques

## Contents

- Bokeh design
- Matching a real lens in Cycles
- Edge artefacts and how renderers avoid them
- Holding type and logos
- Focus stacks and tilted planes
- Noise in defocused areas

## Bokeh design

Bokeh is only as interesting as the highlights: small, bright, isolated sources against dark, well behind (or in front of) focus. Design them as set dressing with a chosen disc size: solve `dof_calc.py blur` for the distance that gives discs 3 to 8 % of frame width, then place lamps there.

| Aperture | Blender setting | Reads as |
| --- | --- | --- |
| Round | `aperture_blades = 0` | Modern fast prime wide open |
| 7 to 11 blades | `aperture_blades = 9` | Stopped-down cine lens |
| 5 or 6 blades | `aperture_blades = 6` | Vintage, more graphic |
| Tall ovals | `aperture_ratio = 2.0` | 2x anamorphic |

- In Blender 5.3.1 `aperture_ratio = 2` halves the disc width and keeps its height. Below 1 widens it.
- With blades and rotation 0, one vertex of a background disc points to frame left. `aperture_rotation` is in radians.
- An anamorphic look also needs its aspect, flare and distortion choices; oval bokeh alone is one cue.
- Real lenses add what the CG camera does not: cat's-eye clipping towards the corners from optical vignetting (it lessens on stopping down), bright or soft disc rims from spherical aberration, rings from aspheric surfaces, a doughnut from mirror lenses. Add them in post with custom kernels only if the brief is to match a lens.
- Brightness decides visibility. A source of radiance L spread over a disc 40 times its width keeps 1/1600 of L per pixel: emitters need values far above 1 (the example scene uses emission strength 60).

## Matching a real lens in Cycles

Cycles starts rays on an aperture of radius f / (2N) and converges them on the focus plane of a pinhole projection. Measured on 5.3.1, blur matched `f^2 / (N s) * |1 - s/d|` within 0.2 % on discs of 30 to 60 px and 1 % on a 7 px disc. A real lens extended to focus has image distance `f s / (s - f)`.

| Focus | 100 mm lens: real blur / Cycles blur |
| --- | --- |
| 3 m | 1.03 |
| 1 m | 1.11 |
| 0.4 m | 1.33 |

To match a plate, key `aperture_fstop = N (s - f) / s` together with focus (`--match-real-lens`), and animate focal length from the plate's solve for breathing. Orthographic cameras use a radius of 1 / (2N) instead.

## Edge artefacts and how renderers avoid them

A single image plus depth lacks what is hidden behind a foreground edge. Every post and real-time method chooses an approximation.

- **Halo (sharp ring round soft object):** blur was chosen from the pixel's own depth only, so foreground blur cannot spill outward. Cure: dilate the near field, or gather using the sample's disc size.
- **Background bleeding onto the sharp subject:** background taps were accepted by a sharp pixel. Cure: a sample behind the centre pixel may not reach further than the centre pixel's own blur (the rule in `lens-dof-pass.js`, after Gustafsson's single-pass gather).
- **Hard outline on a soft mid-ground object against a softer background:** gather filters that limit by both radii (Blender's Defocus node does).
- **Dotted or ringed discs:** tap spacing exceeds highlight size. Cure: prefiltered mips, more taps, fill pass, lower maximum radius.
- **Bright fringes at anti-aliased edges:** edge pixels mix colours but carry one depth. Cure: render at 2x and downsample after defocus.

`defocus.py` splits into layers by blur size, convolves each with the exact aperture shape and composites far to near. Before laying a foreground over the scene it extends the visible background into the hidden area, so the soft edge has something to reveal. That is invention: fine for plain backgrounds, visible with structured ones. Separate layers are the real cure. Against a Cycles reference on the example scene, mean error fell from 49.9 (sharp) to 8.4 (post) of 255.

## Holding type and logos

- Put type on the focus plane facing the camera; a face turned 30 degrees spans `width * sin 30` in depth.
- For end cards, composite type after defocus.
- If a logo on a curved product exceeds the limits, render the logo region from a second, stopped-down pass and blend with a soft mask at matching exposure.

## Focus stacks and tilted planes

- Macro in CG rarely needs a real stack: render at a higher f-number and light for it, since a renderer has no diffraction. State that it is not physically matched.
- A tilted focus plane (Scheimpflug) is not a Blender camera setting. Approximate it in post by feeding `defocus.py` a depth map with a ramp added (`depth_modified = depth * factor(y)`), saved as `.npy`.

## Noise in defocused areas

Lens sampling adds noise. Small bright emitters seen through a wide aperture are the worst case. Raise samples before raising denoiser strength; denoisers turn uneven disc interiors into blotches that crawl in motion. Keep a fixed seed for stills, an animated seed for sequences. Sampling settings belong to `blender-cycles-rendering`.
