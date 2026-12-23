# Fundamentals

## Contents

- Blur size
- Limits and hyperfocal distance
- Choosing the circle of confusion
- What controls the look
- Sensor size and matching lenses
- Aperture, T-stops and diffraction
- Perception

## Blur size

A point at distance d, seen by a thin lens of focal length f and f-number N focused at s, lands on the sensor as a disc of the aperture's shape with diameter

    b = (f / N) * (|d - s| / d) * (f / (s - f))

`f / N` is the aperture diameter, `|d - s| / d` says how far out of focus the point is, `f / (s - f)` is the magnification at the focus plane. Rearranged,

    b = f^2 / (N (s - f)) * |1 - s/d|

Consequences worth memorising:

- Blur is linear in 1/d, not in d.
- Behind focus it is bounded by `f^2 / (N (s - f))`; in front it grows without bound as d approaches the lens.
- At equal displacement the near side blurs more than the far side.
- The disc in front of focus is the aperture shape turned through 180 degrees. You see it only with non-circular apertures and clipped discs.

Pixels: `b_px = b * image_width_px / sensor_width`, where `sensor_width` is the part of the sensor that spans the image width, not the figure on the spec sheet:

| Frame | Millimetres across the image, 36 x 24 sensor |
| --- | --- |
| 16:9 or any landscape crop at full width | 36 |
| 9:16, camera turned on its side | 20.25 (the full 36 mm height sets the crop) |
| 9:16, cropped from a horizontal frame | 13.5 |
| 9:16 in Blender, `sensor_fit` AUTO, `sensor_width` 36 | 20.25 |
| 9:16 in Blender, `sensor_fit` HORIZONTAL | 36 |

## Limits and hyperfocal distance

Setting b = c and solving for d gives the near and far limits. With `H = f^2 / (N c) + f`:

    near = s (H - f) / (H + s - 2f)
    far  = s (H - f) / (H - s)        infinite when s >= H
    total (when s << H and s >> f)  ~= 2 N c s^2 / f^2

In magnification m terms the total for close work is about `2 N c (m + 1) / m^2`: it depends on how large the subject is in frame, hardly on focal length.

To hold n to F, focus at the harmonic mean `2nF / (n + F)`, then

    N = f^2 (s/n - 1) / (c (s - f))

These formulas reproduce ZEISS's printed Supreme Prime tables (0.025 mm circle of confusion) to the millimetre; `tests/test_optics.py` holds the values. Printed tables measure from the film plane and use real lens data, so at minimum focus a few millimetres of difference is normal.

Hyperfocal distances in metres, c = 0.025 mm:

| Focal | f/2 | f/2.8 | f/4 | f/5.6 | f/8 | f/11 |
| --- | --- | --- | --- | --- | --- | --- |
| 18 | 6.50 | 4.65 | 3.26 | 2.33 | 1.64 | 1.20 |
| 25 | 12.53 | 8.95 | 6.28 | 4.49 | 3.15 | 2.30 |
| 35 | 24.54 | 17.54 | 12.29 | 8.79 | 6.16 | 4.49 |
| 50 | 50.05 | 35.76 | 25.05 | 17.91 | 12.55 | 9.14 |
| 85 | 144.59 | 103.30 | 72.33 | 51.69 | 36.21 | 26.36 |

Depth of field for product work (100 mm lens, full frame, d/1500), by width of the scene across the frame:

| Frame width | f/2 | f/2.8 | f/5.6 | f/8 | f/11 |
| --- | --- | --- | --- | --- | --- |
| 10 cm (a watch) | 1.2 mm | 1.7 mm | 3.4 mm | 4.8 mm | 6.7 mm |
| 30 cm (a bottle) | 9.0 mm | 12.6 mm | 25 mm | 36 mm | 49 mm |
| 1 m (waist up) | 92 mm | 129 mm | 259 mm | 370 mm | 511 mm |
| 2 m (standing group) | 363 mm | 509 mm | 1.02 m | 1.47 m | 2.06 m |

A watch face at f/5.6 has a few millimetres. Plan a focus stack, a tilted focus plane, or composited sharp elements rather than hoping for f/16.

## Choosing the circle of confusion

c is the largest disc a viewer takes for a point. It follows from the finished image, not from the camera.

| Convention | Full-frame value | Use |
| --- | --- | --- |
| Sensor diagonal / 1500 | 0.029 mm | Stills habit, quick estimates |
| 0.025 mm (also used for Super 35) | 0.025 mm | Cinema lens tables, on-set agreement with a focus puller |
| 2 px of a 1920 delivery | 0.0375 mm | Web and social; matches what survives encoding |
| 2 px of a 3840 delivery | 0.019 mm | 4K viewed close, pack shots people pause on |

State which one you used. "In focus" without c has no meaning. If legible type is the requirement, use 1 to 1.5 px.

## What controls the look

| Change | Depth of field | Background blur | Framing |
| --- | --- | --- | --- |
| Stop down (N up) | deeper | smaller | same |
| Move camera back, same lens | deeper | smaller | subject smaller |
| Longer lens, same position | shallower | larger | tighter |
| Longer lens, camera moved back for same subject size | about the same | larger | narrower background |
| Move background further from subject | same | larger, up to the infinity limit | same |

The fourth row: at magnification 0.1 and f/2.8 on full frame, 24, 35, 50, 85 and 135 mm all give about 15 mm of depth (c = 0.025 mm), while the blur of a point at infinity is 0.86, 1.25, 1.79, 3.04 and 4.82 mm.

## Sensor size and matching lenses

Active sizes used by the scripts (override with `--sensor-width`; recording modes crop, so read the camera's sheet):

| Name | mm |
| --- | --- |
| full-frame | 36 x 24 |
| super35 | 24.89 x 18.66 |
| aps-c | 23.5 x 15.6 |
| micro-four-thirds | 17.3 x 13.0 |
| 1-inch | 13.2 x 8.8 |
| super16 | 12.52 x 7.41 |

With k = new width / old width, focal length x k and f-number x k from the same position gives the same framing and practically the same blur: 50 mm f/2.8 full frame is about 35 mm f/1.9 on Super 35. A small sensor is not deeper at equal framing and equal entrance pupil; it is deeper because the same f-number is a smaller pupil.

## Aperture, T-stops and diffraction

- Depth of field follows the f-number N. Exposure follows the T-stop, `T = N / sqrt(transmittance)`. A lens transmitting 75 % at f/2 is about T2.3.
- Stops: 1, 1.4, 2, 2.8, 4, 5.6, 8, 11, 16, 22. Each halves the light and divides blur by 1.41.
- Airy disc diameter to the first dark ring is `2.44 * wavelength * N`: 0.0054 mm at f/4, 0.0148 mm at f/11, 0.030 mm at f/22 (550 nm). When it passes c, stopping down softens everything.

## Perception

Working heuristics, not standards. Judge the frame.

- Viewers go to the sharpest, highest-contrast region. A bright defocused disc can still win over a sharp dim subject.
- Background blur as a share of image width: below 0.3 % looks slightly soft, as if missed; 0.3 to 1 % is gentle separation; 1 to 3 % clear separation with the setting readable; above 5 % the background is colour and light only.
- A nearly sharp background competes with the subject. Commit: either readable or clearly soft.
- Heavy blur across a scene several metres wide reads as a miniature, because lenses rarely produce it there. That is also how to fake a miniature on purpose.
- Eyes first for people: focus on the nearer eye. Products: the brand face or the front edge, and keep the whole logo within limits.
