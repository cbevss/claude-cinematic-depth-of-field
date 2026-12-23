// One scene, four ways: sharp, the thin-lens pass, three.js BokehPass and the
// postprocessing library's DepthOfFieldEffect. Query: ?mode=lens&focus=0.595
import * as THREE from 'three';
import { EffectComposer } from 'three/addons/postprocessing/EffectComposer.js';
import { RenderPass } from 'three/addons/postprocessing/RenderPass.js';
import { BokehPass } from 'three/addons/postprocessing/BokehPass.js';
import { OutputPass } from 'three/addons/postprocessing/OutputPass.js';
import * as PP from 'postprocessing';
import { LensDofPass, blurDiameterPx, verticalFovDegrees } from './lens-dof-pass.js';

const query = new URLSearchParams(location.search);
const number = (name, fallback) => (query.has(name) ? Number(query.get(name)) : fallback);
const mode = query.get('mode') ?? 'lens';
const width = number('width', 640);
const height = Math.round((width * 9) / 16);
const lens = {
  lensMm: number('lens', 85), fstop: number('fstop', 2), focus: number('focus', 0.595),
  sensorWidthMm: 36, blades: number('blades', 0), ratio: number('ratio', 1), maxRadiusFraction: 0.08,
};

const renderer = new THREE.WebGLRenderer({ antialias: false, preserveDrawingBuffer: true });
renderer.setSize(width, height);
document.body.append(renderer.domElement);

const scene = new THREE.Scene();
scene.background = new THREE.Color(0x05060a);
const camera = new THREE.PerspectiveCamera(
  verticalFovDegrees(lens.lensMm, lens.sensorWidthMm, width / height), width / height, 0.1, 20);
camera.position.set(0, 0.085, 0);

function checker(colour, repeats) {
  const data = new Uint8Array([...colour, 255, 12, 12, 12, 255, 12, 12, 12, 255, ...colour, 255]);
  const texture = new THREE.DataTexture(data, 2, 2);
  texture.colorSpace = THREE.SRGBColorSpace;
  texture.wrapS = texture.wrapT = THREE.RepeatWrapping;
  texture.repeat.set(repeats, repeats);
  texture.needsUpdate = true;
  return texture;
}
function add(geometry, material, x, y, depth) {
  const mesh = new THREE.Mesh(geometry, material);
  mesh.position.set(x, y, -depth); // three.js looks down -Z
  scene.add(mesh);
  return mesh;
}
const standard = (options) => new THREE.MeshStandardMaterial(options);
const emissive = (hex, strength) => new THREE.MeshBasicMaterial({
  color: new THREE.Color(hex).multiplyScalar(strength) });

if (mode === 'edge' || query.has('edge')) {
  // Calibration target: a bright half plane at a known depth.
  add(new THREE.PlaneGeometry(10, 10), emissive(0xffffff, 0.8), 5, 0.085, number('edge', 1.5));
} else {
  add(new THREE.PlaneGeometry(3, 4).rotateX(-Math.PI / 2), standard({ map: checker([60, 50, 44], 40), roughness: 0.5 }), 0, 0, 1.8);
  add(new THREE.CylinderGeometry(0.028, 0.028, 0.08, 64), standard({ color: 0xc27a2c, roughness: 0.25, metalness: 0.6 }), -0.045, 0.04, 0.625);
  add(new THREE.PlaneGeometry(0.032, 0.036), standard({ map: checker([225, 215, 195], 4), roughness: 0.7 }), -0.045, 0.038, 0.595);
  add(new THREE.CylinderGeometry(0.015, 0.015, 0.024, 48), standard({ color: 0xe6b35a, roughness: 0.3, metalness: 1 }), -0.045, 0.103, 0.625);
  add(new THREE.CylinderGeometry(0.009, 0.009, 0.012, 32), standard({ color: 0xe6b35a, roughness: 0.3, metalness: 1 }), -0.045, 0.086, 0.625);
  add(new THREE.BoxGeometry(0.085, 0.14, 0.05), standard({ map: checker([50, 130, 140], 5), roughness: 0.6 }), 0.085, 0.07, 1.025);
  let seed = 7;
  const random = () => (seed = (seed * 48271) % 2147483647) / 2147483647;
  const lamps = [0xffa040, 0xffd9a0, 0x73a6ff].map((c) => emissive(c, 12));
  const ball = new THREE.IcosahedronGeometry(0.006, 2);
  for (let i = 0; i < 46; i++) add(ball, lamps[i % 3], random() * 1.5 - 0.75, random() * 0.45, 2.9 + random() * 0.4);
  scene.add(new THREE.HemisphereLight(0x8899bb, 0x221a14, 0.6));
  const key = new THREE.DirectionalLight(0xfff0e0, 3);
  key.position.set(-1, 1.2, 1);
  scene.add(key);
}

// The two library effects have no optical controls, so their settings are fitted
// to agree with the lens at the carton's depth.
const match = number('match', 1.0);
const atMatch = Math.abs(blurDiameterPx(match, { ...lens, widthPx: width }));

let composer;
if (mode === 'postprocessing') {
  renderer.toneMapping = THREE.NoToneMapping;
  composer = new PP.EffectComposer(renderer, { frameBufferType: THREE.HalfFloatType });
  composer.addPass(new PP.RenderPass(scene, camera));
  const effect = new PP.DepthOfFieldEffect(camera, {
    focusDistance: lens.focus, focusRange: match - lens.focus, bokehScale: atMatch / 4,
    resolutionScale: 1,
  });
  composer.addPass(new PP.EffectPass(camera, effect));
} else {
  composer = new EffectComposer(renderer);
  if (mode === 'lens' || mode === 'edge') {
    composer.addPass(new LensDofPass(scene, camera, lens));
  } else {
    composer.addPass(new RenderPass(scene, camera));
    if (mode === 'bokehpass') {
      // BokehShader taps reach 0.4 * aperture * (distance - focus) in UV units.
      composer.addPass(new BokehPass(scene, camera, {
        focus: lens.focus,
        aperture: atMatch / 2 / width / (0.4 * (match - lens.focus)),
        maxblur: lens.maxRadiusFraction / 0.4,
      }));
    }
  }
  composer.addPass(new OutputPass());
}
composer.setSize(width, height);
composer.render();
window.__result = { mode, width, height, atMatch, revision: THREE.REVISION };
