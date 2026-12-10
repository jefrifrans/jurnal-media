/* Rahwana 3D — figur wayang (potongan PNG bertebal) di hero landing page.
   Progressive enhancement: <img> asli tetap tampil sampai WebGL siap. */
import * as THREE from "./vendor/three.min.js";

const panel = document.querySelector(".lp-kayon-panel");
const canvas = document.createElement("canvas");
const hasWebGL = !!document.createElement("canvas").getContext("webgl2");
if (panel && hasWebGL) init(panel, canvas);

function init(panel, canvas) {
  const reduceMotion = matchMedia("(prefers-reduced-motion: reduce)").matches;
  canvas.className = "lp-kayon-3d";
  canvas.setAttribute("aria-hidden", "true");

  const renderer = new THREE.WebGLRenderer({ canvas, alpha: true, antialias: true });
  renderer.setPixelRatio(Math.min(devicePixelRatio, 2));
  const scene = new THREE.Scene();
  const camera = new THREE.PerspectiveCamera(30, 1, 0.1, 50);
  camera.position.set(0, -0.12, 4.6); // figur sedikit naik, sisakan ruang caption

  const puppet = new THREE.Group();
  scene.add(puppet);

  new THREE.TextureLoader().load("/static/uploads/img/rahwana-cut.png", (tex) => {
    tex.colorSpace = THREE.SRGBColorSpace;
    tex.anisotropy = renderer.capabilities.getMaxAnisotropy();
    const h = 2.2, w = h * tex.image.width / tex.image.height;
    const geo = new THREE.PlaneGeometry(w, h);

    // Ketebalan "kulit": tumpukan siluet gelap di belakang wajah depan.
    const LAYERS = 14, DEPTH = 0.07;
    for (let i = LAYERS; i >= 0; i--) {
      const front = i === 0, back = i === LAYERS;
      const mat = new THREE.MeshBasicMaterial({
        map: tex, alphaTest: front ? 0.5 : 0.85, side: THREE.DoubleSide,
        color: front ? 0xffffff : back ? 0x9a7a5c : 0x4a3428,
      });
      const m = new THREE.Mesh(geo, mat);
      m.position.z = -i * (DEPTH / LAYERS);
      puppet.add(m);
    }
    puppet.position.z = DEPTH / 2;

    resize();
    panel.classList.add("is-3d");
    reduceMotion ? render() : renderer.setAnimationLoop(tick);
  });

  // Interaksi: miring mengikuti kursor, drag untuk memutar.
  let tiltX = 0, tiltY = 0, spin = 0, spinVel = 0, dragX = null;
  panel.addEventListener("pointermove", (e) => {
    const r = panel.getBoundingClientRect();
    tiltY = ((e.clientX - r.left) / r.width - 0.5) * 0.6;
    tiltX = ((e.clientY - r.top) / r.height - 0.5) * 0.3;
    if (dragX !== null) { spinVel = (e.clientX - dragX) * 0.01; spin += spinVel; dragX = e.clientX; }
  });
  panel.addEventListener("pointerdown", (e) => { dragX = e.clientX; panel.setPointerCapture(e.pointerId); });
  const endDrag = () => { dragX = null; };
  panel.addEventListener("pointerup", endDrag);
  panel.addEventListener("pointercancel", endDrag);
  panel.addEventListener("pointerleave", () => { tiltX = tiltY = 0; });

  const clock = new THREE.Clock();
  function tick() {
    const t = clock.getElapsedTime();
    if (dragX === null) { spin += spinVel; spinVel *= 0.95; spin *= 0.97; } // kembali menghadap depan
    const targetY = Math.sin(t * 0.6) * 0.25 + tiltY + spin;
    puppet.rotation.y += (targetY - puppet.rotation.y) * 0.08;
    puppet.rotation.x += (tiltX - puppet.rotation.x) * 0.08;
    puppet.position.y = Math.sin(t * 1.2) * 0.04;
    render();
  }

  function render() { renderer.render(scene, camera); }

  function resize() {
    const { width, height } = panel.getBoundingClientRect();
    renderer.setSize(width, height, false);
    camera.aspect = width / height;
    camera.updateProjectionMatrix();
    if (reduceMotion) render();
  }
  new ResizeObserver(resize).observe(panel);
  panel.prepend(canvas);
}
