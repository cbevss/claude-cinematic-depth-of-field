# Changelog

The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/).

## [1.0.0] - 2026-12-22

### Added

- Skill instructions for choosing aperture, focal length and focus distance, planning focus pulls, and implementing depth of field offline, in post and in real time.
- Depth-of-field calculator: near and far limits, hyperfocal distance, blur size on sensor and in pixels, focus and f-number solver, sensor matching.
- Rack-focus planner with reciprocal-distance interpolation and warnings, and a Blender script that bakes a plan onto a camera.
- Depth-pass defocus in NumPy with round, polygonal and anamorphic apertures, layered input, and image sequences with per-frame focus.
- Blender aperture and bokeh comparison renderer and an image sheet tool.
- Three.js thin-lens depth-of-field pass, compared with `BokehPass` and the `postprocessing` effect.
- Basic, intermediate, advanced and Three.js examples, a plan template with JSON Schema, and tests.
