# Sources

| Source | URL | Version or date of the source | Used for | Checked |
| --- | --- | --- | --- | --- |
| ZEISS depth-of-field tables, Supreme Prime (metres), hosted by Lensrentals | https://www.lensrentals.com/product-assets/31534f5d-3ec2-4eee-a715-3cffd4a7463a/depth%20of%20field%20tables%20zeiss%20supreme%20prime%20lenses%20meter.pdf | c = 0.025 mm tables | Known-answer tests, cinema CoC | 2026-12-22 |
| Wikipedia: Depth of field | https://en.wikipedia.org/wiki/Depth_of_field | Page as fetched | Approximate formulae, motion-picture CoC | 2026-12-22 |
| Wikipedia: Circle of confusion | https://en.wikipedia.org/wiki/Circle_of_confusion | Page as fetched | Blur formula, d/1500, viewing conditions | 2026-12-22 |
| Wikipedia: Hyperfocal distance | https://en.wikipedia.org/wiki/Hyperfocal_distance | Page as fetched | H formula and worked example | 2026-12-22 |
| Wikipedia: F-number | https://en.wikipedia.org/wiki/F-number | Page as fetched | T-stop relation | 2026-12-22 |
| Wikipedia: Airy disk | https://en.wikipedia.org/wiki/Airy_disk | Page as fetched | Diffraction diameter | 2026-12-22 |
| Wikipedia: Bokeh | https://en.wikipedia.org/wiki/Bokeh | Page as fetched | Aperture shape, anamorphic, mirror lenses | 2026-12-22 |
| Wikipedia: Vignetting | https://en.wikipedia.org/wiki/Vignetting | Page as fetched | Cat's-eye bokeh | 2026-12-22 |
| Wikipedia: Breathing (lens) | https://en.wikipedia.org/wiki/Breathing_(lens) | Page as fetched | Focus breathing | 2026-12-22 |
| Wikipedia: Focus puller | https://en.wikipedia.org/wiki/Focus_puller | Page as fetched | Marks and measuring practice | 2026-12-22 |
| Wikipedia: 35 mm movie film | https://en.wikipedia.org/wiki/35_mm_movie_film | Page as fetched | Super 35 image area (the page gives 24.89 x 18.67) | 2026-12-22 |
| The Black and Blue: rack focus timing | https://www.theblackandblue.com/2012/09/12/rack-focus-timing/ | 2012-09-12 | Timing a pull against action and tone | 2026-12-22 |
| Blender API: CameraDOFSettings | https://docs.blender.org/api/current/bpy.types.CameraDOFSettings.html | current | Property names and ranges | 2026-12-22 |
| Blender manual: Cameras | https://docs.blender.org/manual/en/latest/render/cameras.html | latest | Focus object, blades, rotation, ratio, sensor fit | 2026-12-22 |
| Blender manual: Defocus node | https://docs.blender.org/manual/en/latest/compositing/types/filter/blur/defocus.html | latest | Node behaviour | 2026-12-22 |
| Blender manual: Render passes | https://docs.blender.org/manual/en/latest/render/layers/passes.html | latest | Depth pass cautions | 2026-12-22 |
| Blender manual: EEVEE depth of field | https://docs.blender.org/manual/en/latest/render/eevee/render_settings/depth_of_field.html | latest | EEVEE method and settings | 2026-12-22 |
| Cycles camera sync source | https://projects.blender.org/blender/blender/raw/branch/main/intern/cycles/blender/camera.cpp | main branch | Aperture size, planar focus-object distance | 2026-12-22 |
| Cycles camera kernel source | https://projects.blender.org/blender/blender/raw/branch/main/intern/cycles/kernel/camera/camera.h | main branch | Ray construction, anamorphic ratio | 2026-12-22 |
| Defocus node source | https://projects.blender.org/blender/blender/raw/branch/main/source/blender/nodes/composite/nodes/node_composite_defocus.cc | main branch | Thin-lens radius, defaults | 2026-12-22 |
| three.js docs: BokehPass | https://threejs.org/docs/pages/BokehPass.html | r187 package also read | Options | 2026-12-22 |
| postprocessing docs: DepthOfFieldEffect | https://pmndrs.github.io/postprocessing/public/docs/class/src/effects/DepthOfFieldEffect.js~DepthOfFieldEffect.html | 6.39.6 package also read | Options | 2026-12-22 |
| Dennis Gustafsson: bokeh depth of field in a single pass | https://blog.voxagon.se/2018/05/04/bokeh-depth-of-field-in-single-pass.html | 2018-05-04 | Golden-angle gather and background clamp | 2026-12-22 |

Where documentation and behaviour were compared by running them: Cycles blur size, focus-object distance, unit scale, aperture ratio and blade orientation were measured on Blender 5.3.1.
