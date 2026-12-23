// Thin-lens depth of field for three.js (WebGL renderer, EffectComposer).
// Blur size comes from focal length, f-number, focus distance and planar depth,
// in the same units as the calculator: scene units are metres.
import {
  DepthTexture, HalfFloatType, LinearMipmapLinearFilter, ShaderMaterial, UnsignedIntType, Vector2, WebGLRenderTarget,
} from 'three';
import { FullScreenQuad, Pass } from 'three/addons/postprocessing/Pass.js';

// Signed blur diameter in pixels: negative in front of focus, positive behind.
export function blurDiameterPx(depth, { lensMm, fstop, focus, sensorWidthMm, widthPx }) {
  const atInfinity = (lensMm * lensMm) / (fstop * (focus * 1000 - lensMm));
  return atInfinity * (1 - focus / depth) * (widthPx / sensorWidthMm);
}

// three.js cameras take a vertical field of view.
export function verticalFovDegrees(lensMm, sensorWidthMm, aspect) {
  return (2 * Math.atan(sensorWidthMm / aspect / (2 * lensMm)) * 180) / Math.PI;
}

const vertexShader = /* glsl */ `
  varying vec2 vUv;
  void main() { vUv = uv; gl_Position = vec4(position.xy, 0.0, 1.0); }
`;

const fragmentShader = /* glsl */ `
  #include <packing>
  uniform sampler2D tColor;
  uniform sampler2D tDepth;
  uniform vec2 resolution;
  uniform float cameraNear, cameraFar, focus, radiusAtInfinity, maxRadius;
  uniform float blades, rotation, ratio;
  varying vec2 vUv;

  float radiusAt(vec2 uv) {
    float z = -perspectiveDepthToViewZ(texture2D(tDepth, uv).x, cameraNear, cameraFar);
    return clamp(radiusAtInfinity * (1.0 - focus / z), -maxRadius, maxRadius);
  }
  float depthAt(vec2 uv) {
    return -perspectiveDepthToViewZ(texture2D(tDepth, uv).x, cameraNear, cameraFar);
  }
  // Polygonal aperture: radius of the edge in a given direction, 1 at a vertex.
  float apertureEdge(float angle) {
    if (blades < 3.0) return 1.0;
    float sector = 6.28318530718 / blades;
    float local = mod(angle - rotation - 3.14159265359, sector) - 0.5 * sector;
    return cos(0.5 * sector) / cos(local);
  }

  void main() {
    float centreDepth = depthAt(vUv);
    float centreRadius = abs(radiusAt(vUv));
    // Interleaved gradient noise turns the sample pattern per pixel.
    float spin = 6.28318530718 * fract(52.9829189 * fract(dot(gl_FragCoord.xy, vec2(0.06711056, 0.00583715))));

    float own = max(centreRadius, 0.5);
    vec3 sum = texture2D(tColor, vUv).rgb / (own * own);
    float total = 1.0 / (own * own);
    float spacing = maxRadius * maxRadius / float(SAMPLES);

    for (int i = 0; i < SAMPLES; i++) {
      float r = sqrt((float(i) + 0.5) / float(SAMPLES)) * maxRadius;
      float a = float(i) * 2.39996322973 + spin;
      // ratio > 1 narrows the disc horizontally (anamorphic-style ovals).
      vec2 offset = vec2(cos(a) / ratio, sin(a)) * r;
      vec2 uv = vUv + offset / resolution;
      float sampleDepth = depthAt(uv);
      float signedRadius = radiusAt(uv);
      float sampleRadius = abs(signedRadius);
      // A surface behind this pixel cannot spread over it further than this
      // pixel is itself blurred: that stops the background bleeding onto a
      // sharp foreground.
      if (sampleDepth > centreDepth) sampleRadius = min(sampleRadius, centreRadius);
      // The disc that reaches us from this sample is the aperture seen from the
      // other side; in front of focus it is inverted.
      float towards = atan(offset.y, -offset.x * ratio);
      if (signedRadius < 0.0) towards += 3.14159265359;
      float reach = sampleRadius * apertureEdge(signedRadius < 0.0 ? towards : towards + 3.14159265359);
      float covered = smoothstep(r - 0.7, r + 0.7, reach);
      float spread = max(sampleRadius, sqrt(spacing));
      float weight = covered / (spread * spread);
      // Mip level from the gap between taps, but never wider than the disc.
      float footprint = min(sqrt(3.14159265359 * spacing), 2.0 * sampleRadius + 1.0);
      sum += textureLod(tColor, uv, max(0.0, log2(footprint) - 0.3)).rgb * weight;
      total += weight;
    }
    gl_FragColor = vec4(sum / total, 1.0);
  }
`;

export class LensDofPass extends Pass {
  constructor(scene, camera, options = {}) {
    super();
    this.scene = scene;
    this.camera = camera;
    this.lens = {
      lensMm: 85, fstop: 2, focus: 0.6, sensorWidthMm: 36, blades: 0, rotation: 0, ratio: 1,
      maxRadiusFraction: 0.05, ...options,
    };
    this.needsSwap = true;
    this.target = new WebGLRenderTarget(1, 1, { type: HalfFloatType, samples: 4 });
    // Mipmaps prefilter the colour: without them a small bright point falls
    // between the taps and its disc breaks up into dots.
    this.target.texture.generateMipmaps = true;
    this.target.texture.minFilter = LinearMipmapLinearFilter;
    this.target.depthTexture = new DepthTexture(1, 1, UnsignedIntType);
    this.material = new ShaderMaterial({
      defines: { SAMPLES: options.samples ?? 200 },
      uniforms: Object.fromEntries(['tColor', 'tDepth', 'cameraNear', 'cameraFar', 'focus',
        'radiusAtInfinity', 'maxRadius', 'blades', 'rotation', 'ratio']
        .map((n) => [n, { value: null }]).concat([['resolution', { value: new Vector2(1, 1) }]])),
      vertexShader,
      fragmentShader,
      depthTest: false,
      depthWrite: false,
    });
    this.quad = new FullScreenQuad(this.material);
  }

  setSize(width, height) {
    this.target.setSize(width, height);
    this.material.uniforms.resolution.value.set(width, height);
  }

  render(renderer, writeBuffer) {
    renderer.setRenderTarget(this.target);
    renderer.clear();
    renderer.render(this.scene, this.camera);

    const u = this.material.uniforms;
    const { lensMm, fstop, focus, sensorWidthMm } = this.lens;
    const widthPx = u.resolution.value.x;
    u.tColor.value = this.target.texture;
    u.tDepth.value = this.target.depthTexture;
    u.cameraNear.value = this.camera.near;
    u.cameraFar.value = this.camera.far;
    u.focus.value = focus;
    u.radiusAtInfinity.value = 0.5 * blurDiameterPx(Infinity, { lensMm, fstop, focus, sensorWidthMm, widthPx });
    u.maxRadius.value = this.lens.maxRadiusFraction * widthPx;
    u.blades.value = this.lens.blades;
    u.rotation.value = this.lens.rotation;
    u.ratio.value = this.lens.ratio;
    renderer.setRenderTarget(this.renderToScreen ? null : writeBuffer);
    this.quad.render(renderer);
  }

  dispose() {
    this.target.dispose();
    this.material.dispose();
    this.quad.dispose();
  }
}
