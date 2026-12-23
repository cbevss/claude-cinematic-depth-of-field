# Quality control

Fill in per shot. c is the circle of confusion in delivery pixels.

## Before rendering

- [ ] Primary subject named for every beat.
- [ ] Sensor width, sensor fit, lens, f-number and focus distance recorded.
- [ ] Scene is in metres (measure a known object).
- [ ] `dof_calc.py blur` run for the subject's front and back and for the background.
- [ ] Legibility items (logo, price, claim) have blur of at most 1.5 px at delivery width.
- [ ] Rack plan has no warnings, or each is accepted with a reason.

## On a still at 100 %

- [ ] Nearest critical surface and furthest critical surface both at most c.
- [ ] No halo, bleed, hard outline or stair-stepped depth edge.
- [ ] Bokeh discs are filled evenly, with no dot pattern or clipping at a maximum radius.
- [ ] Disc shape matches the brief (blade count, rotation, ratio).
- [ ] Highlights stayed brighter than their surroundings after the view transform, with hue intact.

## In motion at delivery size

- [ ] Focus lands on or before the marked beat.
- [ ] No frame-to-frame flicker or crawling noise in defocused areas.
- [ ] No unintended run of more than a few frames with nothing sharp.
- [ ] A defocused highlight does not pull the eye from the subject.
- [ ] Keyed focus equals the plan (`examples/advanced/render_rack.py` checks every frame).

## Numeric thresholds

| Check | Accept |
| --- | --- |
| Subject blur on hold frames | at most c (default 2 px) |
| Destination blur before a rack, at 1920 | at least 6 px (working heuristic) |
| Readable pull duration | 0.4 to 1 s unless the edit asks otherwise |
| Post defocus against camera-DoF reference | inspect wherever the difference exceeds 25 of 255 |
| Renderer blur against formula (calibration edge) | within 5 % offline, 10 % real time |
