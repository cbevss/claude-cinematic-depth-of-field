# Basic: size a product shot before rendering

Demonstrates: from two distances to a lens setting, then a check of what goes soft. Python only. Run from the repository root.

```bash
python scripts/dof_calc.py solve --focal 100 --near 0.55 --far 0.57 --coc-px 2 --width-px 1920
python scripts/dof_calc.py blur --focal 100 --fstop 11 --focus 0.56 --at 0.55 0.57 1.5 --coc-px 2 --width-px 1920
```

Expected output:

```text
coc_mm                           0.0375
focus_m                          0.560
widest_fstop                     10.36
airy_disc_mm                     0.0139
diffraction_exceeds_coc          False
CoC 0.0375 mm, focus 0.560 m
 object m   blur mm  % width       px  sharp
    0.550     0.036     0.10      1.9  yes
    0.570     0.035     0.10      1.8  yes
    1.500     1.238     3.44     66.1  no
```

Reading it: a 20 mm deep product face at 100 mm needs about f/11 (10.4 is the widest that holds it); the background one metre further on still blurs by 3.4 % of the width.

Status: Tested (Python 3.13).
