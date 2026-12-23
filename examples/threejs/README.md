# Three.js: lens-based depth of field, compared with two library effects

`lens-dof-pass.js` is an `EffectComposer` pass driven by focal length, f-number, focus distance and sensor width, with polygonal and oval apertures. `main.js` renders one scene four ways. `capture.mjs` serves this folder on localhost, drives headless Chrome and writes PNGs. Run from this folder.

```bash
npm install
node capture.mjs --out out --verify
```

Needs Node.js and an installed Google Chrome. Versions are pinned in `package.json` (`postprocessing` 6.39.6 does not accept three 0.188). The lens pass itself was also run on 0.188.0 with the same `--verify` result.

`--verify` defocuses a straight edge and compares the measured disc with the thin-lens formula:

| Focus m | Edge m | f-number | Predicted px | Measured px | Difference |
| --- | --- | --- | --- | --- | --- |
| 0.6 | 1.5 | 2.8 | 53.4 | 54.4 | +1.7 % |
| 0.9 | 0.6 | 2.8 | 28.1 | 28.6 | +1.7 % |
| 2.0 | 8.0 | 1.4 | 35.9 | 36.1 | +0.3 % |

![Sharp, lens pass, BokehPass and postprocessing](../../assets/previews/threejs_comparison.jpg)

The preview was assembled with `scripts/sheet.py` from the four PNGs. `BokehPass` and `DepthOfFieldEffect` have no optical parameters; `main.js` fits them to the lens at the carton's distance. The dot pattern in `BokehPass` comes from its fixed 41 taps at this radius.

Using the pass:

```js
const pass = new LensDofPass(scene, camera, { lensMm: 85, fstop: 2, focus: 0.6, blades: 7 });
composer.addPass(pass);          // instead of RenderPass
composer.addPass(new OutputPass());
pass.lens.focus = 0.8;           // animate
```

Limits: perspective cameras, opaque geometry (transparent surfaces do not write usable depth), no hidden-surface information at foreground edges.

Status: Tested (three 0.187.0, playwright-core 1.66.1, headless Chrome with SwiftShader). Not run on a physical GPU.
