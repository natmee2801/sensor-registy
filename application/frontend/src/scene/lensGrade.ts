import * as THREE from 'three'

/**
 * The last pass on the high tier, in display space: what a real lens adds to a product shot.
 * A vignette, a little colour fringing towards the corners, and fine static grain that keeps
 * the dark gradients from banding. The grain is fixed (no time uniform) so an idle stage still
 * renders nothing.
 */
export const LensGradeShader = {
  name: 'LensGradeShader',
  uniforms: {
    tDiffuse: { value: null as THREE.Texture | null },
    resolution: { value: new THREE.Vector2(1, 1) },
    vignette: { value: 0.32 },
    fringe: { value: 0.0022 },
    grain: { value: 0.022 },
  },
  vertexShader: /* glsl */ `
    varying vec2 vUv;
    void main() {
      vUv = uv;
      gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0);
    }`,
  fragmentShader: /* glsl */ `
    uniform sampler2D tDiffuse;
    uniform vec2 resolution;
    uniform float vignette;
    uniform float fringe;
    uniform float grain;
    varying vec2 vUv;

    float hash(vec2 p) {
      p = fract(p * vec2(443.897, 441.423));
      p += dot(p, p.yx + 19.19);
      return fract((p.x + p.y) * p.x);
    }

    void main() {
      vec2 c = vUv - 0.5;
      // aspect-correct radius so the vignette is round, not the shape of the canvas
      float r = length(c * vec2(resolution.x / resolution.y, 1.0)) / 0.9;
      vec2 shift = c * fringe * r * r;
      vec3 col = vec3(
        texture2D(tDiffuse, vUv + shift).r,
        texture2D(tDiffuse, vUv).g,
        texture2D(tDiffuse, vUv - shift).b
      );
      col *= 1.0 - vignette * smoothstep(0.35, 1.1, r);
      // grain dithers the dark gradients and fades out in the highlights
      float luma = dot(col, vec3(0.299, 0.587, 0.114));
      float g = hash(floor(vUv * resolution)) - 0.5;
      col += g * grain * (1.0 - smoothstep(0.5, 1.0, luma));
      gl_FragColor = vec4(col, 1.0);
    }`,
}
