# Intermediate: defocus a render in post and score it

Demonstrates: rendering a sharp image with a depth pass, defocusing it with `scripts/defocus.py`, and measuring the result against the same shot rendered with Cycles camera depth of field. Scene: a fictional fragrance bottle in focus (85 mm, f/2, 0.596 m), its carton 0.4 m behind, lamps about 2 m behind the carton. Run from this folder.

```bash
blender -b -t 4 --python-exit-code 1 --python render_passes.py -- --out out
python compare.py --in out --sheet out/comparison.jpg
```

Needs Blender 5.x, NumPy, SciPy, Pillow and OpenEXR.

Result obtained here (960x540; errors in 8-bit sRGB values against the Cycles render):

| Image | Mean absolute error | 99th percentile |
| --- | --- | --- |
| Sharp render | 49.9 | 191.5 |
| `defocus.py` (pinhole model) | 8.4 | 106.9 |

![Sharp render, post defocus and Cycles reference](../../assets/previews/defocus_vs_cycles.jpg)

The remaining large errors sit at disc rims and where the carton and lamps overlap: one view does not contain what is hidden behind a surface. Figures vary slightly between machines.

Status: Tested (Blender 5.3.1 Cycles CPU, NumPy 2.5.5, SciPy 1.18.1, OpenEXR 3.5.5).
