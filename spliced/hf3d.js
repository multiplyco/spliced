// The 3D of a compiled HyperFrames film (film.json "model" scenes), inlined into its index.html by hf.py as a module.
// The same parts as the Remotion kit's src/lib/three, in plain three.js: a studio stage, a .glb (from Blender) or an SVG
// made solid, the kit's finishes, a camera shot. Nothing here keeps time: the page's state script works out each scene's
// state from the film time (window.__spliced3d.seek: p, the camera's progress on the profile's camera curve; t, seconds
// into the scene), when HyperFrames seeks (hf-seek) or the timeline moves, and asks draw(id) for that frame. So a seek,
// a scrub and a render all show the same frame.
// three.js comes from the import map the compiler writes: one pinned version, every file checked against its hash.
import * as THREE from "three";
import { GLTFLoader } from "three/addons/loaders/GLTFLoader.js";
import { SVGLoader } from "three/addons/loaders/SVGLoader.js";
import { RoomEnvironment } from "three/addons/environments/RoomEnvironment.js";
import { clone } from "three/addons/utils/SkeletonUtils.js";
import { MeshoptDecoder } from "three/addons/libs/meshopt_decoder.module.js";

const S = window.__spliced3d;
const DEG = Math.PI / 180;
const LIGHTS = {
  studio: { env: 0.8, hemi: 0.25, key: 2.4, rim: 1.6, keyColor: "#FFF6EC", rimColor: "#E8F0FF" },
  soft: { env: 1.15, hemi: 0.6, key: 0.9, rim: 0.4, keyColor: "#FFFFFF", rimColor: "#FFFFFF" },
  night: { env: 0.22, hemi: 0.08, key: 1.1, rim: 3.2, keyColor: "#FFE2C4", rimColor: "#9EC2FF" },
};

function finish(kind, color) {
  const c = new THREE.Color(color || "#D8D6D0");
  switch (kind) {
    case "clay": return new THREE.MeshStandardMaterial({ color: c, roughness: 0.92, metalness: 0 });
    case "matte": return new THREE.MeshStandardMaterial({ color: c, roughness: 0.62, metalness: 0 });
    case "metal": return new THREE.MeshStandardMaterial({ color: c, roughness: 0.18, metalness: 1 });
    case "brushed": return new THREE.MeshStandardMaterial({ color: c, roughness: 0.42, metalness: 1 });
    case "glass": return new THREE.MeshPhysicalMaterial({ color: c, roughness: 0.04, metalness: 0, transmission: 1, thickness: 0.6, ior: 1.45, attenuationColor: c, attenuationDistance: 2.5 });
    case "frosted": return new THREE.MeshPhysicalMaterial({ color: c, roughness: 0.48, metalness: 0, transmission: 1, thickness: 0.8, ior: 1.4 });
    case "glow": return new THREE.MeshBasicMaterial({ color: c, toneMapped: false });
    default: return new THREE.MeshPhysicalMaterial({ color: c, roughness: 0.32, metalness: 0, clearcoat: 1, clearcoatRoughness: 0.06 });   // gloss
  }
}

function lightUp(scene, renderer, light) {
  const L = LIGHTS[light] || LIGHTS.studio;
  const pmrem = new THREE.PMREMGenerator(renderer);
  scene.environment = pmrem.fromScene(new RoomEnvironment(), 0.04).texture;
  scene.environmentIntensity = L.env;
  scene.add(new THREE.HemisphereLight("#FFFFFF", "#7A7A80", L.hemi));
  const key = new THREE.DirectionalLight(L.keyColor, L.key);
  key.position.set(-4, 7, 5);
  key.castShadow = true;
  key.shadow.mapSize.set(2048, 2048);
  key.shadow.bias = -0.0004;
  key.shadow.normalBias = 0.02;
  Object.assign(key.shadow.camera, { left: -4, right: 4, top: 4, bottom: -4, near: 0.5, far: 40 });
  scene.add(key);
  const rim = new THREE.DirectionalLight(L.rimColor, L.rim);
  rim.position.set(5, 3, -6);
  scene.add(rim);
}

async function modelFrom(c) {
  const gltf = await new GLTFLoader().setMeshoptDecoder(MeshoptDecoder).loadAsync(c.src);
  const root = clone(gltf.scene);
  const keep = new Set();
  if (c.screen) {
    const part = root.getObjectByName(c.screen.part);
    if (!part) throw new Error(`it has no part called "${c.screen.part}"`);
    const tex = await new THREE.TextureLoader().loadAsync(c.screen.src);
    tex.flipY = false;   // glTF's UVs start at the top left
    tex.colorSpace = THREE.SRGBColorSpace;
    const m = new THREE.MeshBasicMaterial({ map: tex, toneMapped: false });
    part.traverse((o) => { if (o.isMesh) { o.material = m; keep.add(o); } });
  }
  const dress = c.finish ? finish(c.finish, c.color) : null;
  root.traverse((o) => {
    if (!o.isMesh) return;
    o.castShadow = o.receiveShadow = true;
    if (dress && !keep.has(o)) o.material = dress;
  });
  let mixer = null;
  if (gltf.animations.length && c.clip !== "none") {
    mixer = new THREE.AnimationMixer(root);
    const clips = c.clip === "all" ? gltf.animations : [c.clip ? gltf.animations.find((a) => a.name === c.clip) : gltf.animations[0]];
    if (!clips[0]) throw new Error(`it has no clip "${c.clip}"; its clips are ${gltf.animations.map((a) => a.name).join(", ")}`);
    clips.forEach((a) => mixer.clipAction(a).play());
  }
  return { root, mixer };
}

async function solidFrom(c) {
  const svg = await new SVGLoader().loadAsync(c.src);
  const shapes = [];
  for (const path of svg.paths) {
    if ((path.userData && path.userData.style && path.userData.style.fill) === "none") continue;
    for (const shape of path.toShapes()) shapes.push({ shape, fill: path.color });
  }
  if (!shapes.length) throw new Error("it has no filled shapes to make solid (outline its strokes first)");
  const box = new THREE.Box2();
  shapes.forEach(({ shape }) => shape.getPoints().forEach((p) => box.expandByPoint(p)));
  const width = Math.max(box.max.x - box.min.x, box.max.y - box.min.y) || 1;
  const depth = 0.08 * width, bevel = 0.012 * width;
  const inner = new THREE.Group();
  for (const { shape, fill } of shapes) {
    const g = new THREE.ExtrudeGeometry(shape, { depth, bevelEnabled: true, bevelThickness: bevel, bevelSize: bevel * 0.8, bevelSegments: 5, curveSegments: 24 });
    const mesh = new THREE.Mesh(g, finish(c.finish || "gloss", c.color || "#" + fill.getHexString(THREE.SRGBColorSpace)));
    mesh.castShadow = mesh.receiveShadow = true;
    inner.add(mesh);
  }
  const ctr = box.getCenter(new THREE.Vector2());
  inner.position.set(-ctr.x, -ctr.y, -depth / 2);
  const root = new THREE.Group();
  root.add(inner);
  root.scale.set(1, -1, 1);   // SVG's y runs down the page
  return { root, mixer: null };
}

async function build(id, c) {
  const canvas = document.getElementById("gl3d-" + id);
  const renderer = new THREE.WebGLRenderer({ canvas, antialias: true, alpha: true, preserveDrawingBuffer: true });
  renderer.setPixelRatio(1);
  renderer.setSize(c.w, c.h, false);
  renderer.toneMapping = THREE.NeutralToneMapping;   // keeps a palette's colours as they are
  renderer.shadowMap.enabled = true;
  const scene = new THREE.Scene();
  if (c.background) scene.background = new THREE.Color(c.background);   // glass bends only what is on the stage
  lightUp(scene, renderer, c.light);
  const made = await (c.kind === "svg" ? solidFrom(c) : modelFrom(c));
  // Its longest side 2 units, standing on the floor at its middle, like the kit's <Model>
  const holder = new THREE.Group();
  holder.add(made.root);
  const box = new THREE.Box3().setFromObject(holder);
  const size = box.getSize(new THREE.Vector3()), centre = box.getCenter(new THREE.Vector3());
  const k = 2 / (Math.max(size.x, size.y, size.z) || 1);
  holder.position.set(-centre.x, -box.min.y, -centre.z);
  const spin = new THREE.Group();
  spin.add(holder);
  spin.scale.setScalar(k);
  scene.add(spin);
  const floor = new THREE.Mesh(new THREE.PlaneGeometry(60, 60), new THREE.ShadowMaterial({ opacity: 0.28, transparent: true }));
  floor.rotation.x = -Math.PI / 2;
  floor.receiveShadow = true;
  scene.add(floor);
  const fov = 30, height = size.y * k;
  const target = new THREE.Vector3(0, height / 2, 0);
  const radius = (size.length() * k) / 2;   // the bounding sphere's, at the stage's scale
  const dist = (radius / Math.sin((fov / 2) * DEG)) * (c.side ? 1.25 : 1.05);
  const camera = new THREE.PerspectiveCamera(fov, c.w / c.h, 0.1, 200);
  if (c.offset) camera.setViewOffset(c.w, c.h, -c.offset[0] * c.w, -c.offset[1] * c.h, c.w, c.h);   // the object beside the words
  return { renderer, scene, camera, mixer: made.mixer, spin, target, dist };
}

const at = (target, dist, height, angle) =>
  new THREE.Vector3(target.x + Math.sin(angle * DEG) * dist, target.y + height, target.z + Math.cos(angle * DEG) * dist);

function frame(id) {
  const b = S.built[id], c = S.scenes[id], st = S.state[id];
  if (!b || !st) return;
  const p = st.p, lerp = (a, z) => a + (z - a) * p;
  const { target, dist } = b;
  let pos;
  switch (c.shot) {
    case "still": pos = at(target, dist, dist * 0.12, 0); break;
    case "turntable": pos = at(target, dist, dist * 0.12, 0); break;
    case "push-in": pos = at(target, lerp(dist * 1.35, dist * 0.95), dist * 0.1, 0); break;
    case "crane": pos = at(target, dist, lerp(-dist * 0.05, dist * 0.45), 0); break;
    default: pos = at(target, dist, dist * 0.15, lerp(-25, 25));   // orbit
  }
  b.camera.position.copy(pos);
  b.camera.lookAt(target);
  b.spin.rotation.y = c.shot === "turntable" ? (st.t / c.dur) * Math.PI * 2 : 0;   // a turntable is linear time: one turn a scene
  if (b.mixer) b.mixer.setTime(Math.max(0, st.t));
  b.renderer.render(b.scene, b.camera);
}

S.built = {};
Promise.all(Object.entries(S.scenes).map(([id, c]) => build(id, c).then((b) => { S.built[id] = b; }, (e) => {
  console.error(`Spliced 3D: scene ${id}: ${c.src} couldn't be shown: ${e && e.message ? e.message : e}`);
}))).then(() => {
  S.draw = frame;
  S.seek(window.__hfThreeTime ?? S.time);   // the frame the film is on now
  S.done();
});
