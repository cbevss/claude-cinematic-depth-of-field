# Compatibility

Statuses: `Tested` (run for this release, Windows 11), `Documented, not tested`, `Conceptual`.

| Component | Version | Status | Notes |
| --- | --- | --- | --- |
| `dof_core.py`, `dof_calc.py`, `rack_focus.py`, `sheet.py` | Python 3.13.x | Tested | Standard library only; `sheet.py` needs Pillow 13.0 |
| `defocus.py` | NumPy 2.5.5, SciPy 1.18.1, Pillow 13.0, OpenEXR 3.5.5 | Tested | OpenEXR only for `.exr` |
| Blender camera DoF scripts | 5.3.1, Cycles CPU | Tested | |
| Compositor Defocus node snippet | 5.3.1 | Tested | 5.x uses `scene.compositing_node_group`; `scene.node_tree` is gone |
| Compositor setup on 4.x | 4.2 LTS | Documented, not tested | Uses `scene.use_nodes` and `scene.node_tree`; `media_type` does not exist |
| `CameraDOFSettings` names | 5.3.1 | Tested | `use_dof`, `focus_object`, `focus_subtarget`, `focus_distance`, `aperture_fstop`, `aperture_blades`, `aperture_rotation`, `aperture_ratio` |
| EEVEE depth of field | 5.3.1 | Documented, not tested | Render settings `scene.eevee.bokeh_max_size`, `bokeh_threshold`, `bokeh_neighbor_max`, `use_bokeh_jittered`, `bokeh_overblur` exist on 5.3.1; images were not compared |
| `lens-dof-pass.js` | three 0.187.0, WebGL 2, headless Chrome with SwiftShader | Tested | Not run on a physical GPU or mobile device |
| `lens-dof-pass.js` | three 0.188.0 (released after the pin) | Tested | Same `--verify` result. The example stays on 0.187.0 because of the `postprocessing` peer range |
| three `BokehPass` | 0.187.0 | Tested | |
| `postprocessing` `DepthOfFieldEffect` | 6.39.6 (peer: three >= 0.168.0 < 0.188.0) | Tested | 6.x takes `focusDistance` and `focusRange` in world units |
| three WebGPU `dof()` node | 0.187.0 | Documented, not tested | `dof(color, viewZ, focusDistance, focalLength, bokehScale)` from `three/addons/tsl/display/DepthOfFieldNode.js`; `focalLength` is a world-space ramp length, not a lens |
| macOS, Linux | | Documented, not tested | No platform-specific code; CI runs the Python tests on Ubuntu |

## Differences between depth-of-field implementations

| Implementation | Focus surface | Blur law | Aperture input |
| --- | --- | --- | --- |
| Cycles | Plane | Pinhole projection, `f^2/(N s)` | f-number |
| Blender Defocus node | Plane (Z pass) | Thin lens | own f-number |
| `lens-dof-pass.js`, `defocus.py` | Plane | Thin lens (`defocus.py` also pinhole) | f-number |
| `BokehPass` | Plane | Linear in distance from focus, clamped | unitless `aperture`, `maxblur` in UV |
| `DepthOfFieldEffect` 6.39.6 | Sphere (distance to camera) | `smoothstep` over `focusRange` | `bokehScale` |
| WebGPU `DepthOfFieldNode` | Plane | `smoothstep` over `focalLength` | `bokehScale` |

The library rows were read from the shipped source of those versions. Recheck after upgrading.
