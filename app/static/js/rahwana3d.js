/* Rahwana 3D — figur wayang (potongan PNG bertebal) di hero landing page,
   dengan bulan & awan bergerak di belakangnya (lapisan dari app/static/img/hero/).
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
  const CAM_Y = camera.position.y, CAM_Z = camera.position.z;
  const H = 2.2; // tinggi figur di dunia 3D; semua lapisan berbagi kanvas 800x994 yang sama

  // Lapisan latar (hasil pecahan rahwana-cut.png). Di belakang figur, diskalakan
  // sesuai kedalaman agar saat diam posisinya tepat sama dengan gambar asli.
  // drift = ayunan horizontal (unit dunia), para = kekuatan parallax kursor.
  const DIR = "/static/img/hero/";
  const LAYERS_BG = [
    { file: "moon.png",    z: -0.8,  para: 0.10, moon: true },
    { file: "cloud-0.png", z: -0.35, para: 0.22, drift: 0.05, speed: 0.35, phase: 0 },
    { file: "cloud-1.png", z: -0.3,  para: 0.26, drift: 0.04, speed: 0.45, phase: 2 },
    { file: "cloud-2.png", z: -0.3,  para: 0.26, drift: 0.035, speed: 0.5, phase: 4 },
    { file: "cloud-3.png", z: -0.4,  para: 0.20, drift: 0.05, speed: 0.3, phase: 1 },
    { file: "ground.png",  z: -0.05, para: 0 },
  ];
  const backdrop = [];
  scene.add(puppet);

  const loader = new THREE.TextureLoader();
  const load = (url) => new Promise((ok, fail) => loader.load(url, (t) => {
    t.colorSpace = THREE.SRGBColorSpace;
    t.anisotropy = renderer.capabilities.getMaxAnisotropy();
    ok(t);
  }, undefined, fail));

  Promise.all([load(DIR + "rahwana-figure.png"), ...LAYERS_BG.map((l) => load(DIR + l.file))]).then(([tex, ...bgTex]) => {
    const w = H * tex.image.width / tex.image.height;
    const geo = new THREE.PlaneGeometry(w, H);

    LAYERS_BG.forEach((l, i) => {
      const mesh = new THREE.Mesh(geo, new THREE.MeshBasicMaterial({
        map: bgTex[i], transparent: true, depthWrite: false,
      }));
      const k = (CAM_Z - l.z) / CAM_Z; // skala kompensasi perspektif
      mesh.scale.setScalar(k);
      mesh.position.set(0, CAM_Y * (1 - k), l.z);
      mesh.renderOrder = i;
      mesh.userData = { ...l, baseY: mesh.position.y, k };
      scene.add(mesh);
      backdrop.push(mesh);
    });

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
  }).catch(() => {}); // gagal muat: <img> asli tetap tampil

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
    // Bulan & awan: bergerak pelan + parallax berlawanan arah kursor.
    for (const m of backdrop) {
      const d = m.userData;
      let x = -tiltY * d.para, y = d.baseY + tiltX * d.para * 0.5;
      if (d.moon) {
        y += Math.sin(t * 0.35) * 0.03;
        m.scale.setScalar(d.k * (1 + Math.sin(t * 0.5) * 0.012));
      } else if (d.drift) {
        x += Math.sin(t * d.speed + d.phase) * d.drift;
        y += Math.sin(t * d.speed * 1.7 + d.phase) * 0.012;
      }
      m.position.x += (x - m.position.x) * 0.06; // haluskan
      m.position.y += (y - m.position.y) * 0.06;
    }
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
