// Spliced's 3D for HyperFrames films: three.js on the film's clock. Copied into a film's kit/ by `spliced film kit`
// (and by `film compile` for a plan's model scenes); kit update keeps it current. Don't edit it: it is written over.
//
// The same parts as the Remotion kit's src/lib/three, in plain three.js: a stage lit like a studio, models (.glb from
// Blender, their own animation at film time, a picture on a named part), SVGs made solid, the kit's finishes, camera
// shots, and onScreen for 2D that follows a 3D point. A stage is one world: put as many things in it as the film
// needs, and move them all from one frame function that gets the film's time.
//
//   <canvas id="world"></canvas>
//   <script>
//     Spliced.three(async ({ stage, shots, between }) => {
//       const st = stage(document.getElementById("world"), { light: "studio", ground: 0 });
//       const phone = await st.model("assets/phone.glb", { size: 2.2 });
//       const logo = await st.solid("assets/logo.svg", { size: 1.4 });
//       logo.object.position.set(2.4, 1.2, 0);
//       const a = shots.orbit({ radius: 8, from: -30, to: 10 }), b = shots.pushIn({ from: 7, to: 4, target: [2.4, 1.2, 0] });
//       st.frame((t) => {
//         phone.at(t);                                                         // its Blender animation, at film time
//         logo.object.rotation.y = Spliced.motion.at("move", t, 1.5) * Math.PI;   // object moves on the profile
//         st.shot(between(a, b, Spliced.motion.at("camera", t, 4, 2))(Spliced.motion.at("camera", t, 0, 4)));
//       });
//     });
//   </script>
//
// t is seconds into the composition the canvas is in (the same clock as its GSAP timeline). Nothing here reads a
// clock: a render (hf-seek), a scrub in Studio's preview (the timeline) and a still all show the same frame. Models,
// textures and SVGs are files in the film's folder; the render waits for them before the first frame.
import * as THREE from "three";
import { GLTFLoader } from "three/addons/loaders/GLTFLoader.js";
import { SVGLoader } from "three/addons/loaders/SVGLoader.js";
import { RoomEnvironment } from "three/addons/environments/RoomEnvironment.js";
import { clone } from "three/addons/utils/SkeletonUtils.js";
import { MeshoptDecoder } from "three/addons/libs/meshopt_decoder.module.js";

export { THREE };
const LOOK = /*LOOK*/ {};   // the film kit's look.json: finishes, lights, the rig (shared with the Remotion kit)
const DEG = Math.PI / 180;
const lerp = (a, b, k) => a + (b - a) * k;
const lerp3 = (a, b, k) => [lerp(a[0], b[0], k), lerp(a[1], b[1], k), lerp(a[2], b[2], k)];

// ---------- finishes: what a surface is made of ----------
export const FINISHES = Object.keys(LOOK.finishes);

/** A new material for a finish (clay, matte, gloss, metal, brushed, glass, frosted, glow) in a colour. */
export function finish(kind, color) {
  const d = LOOK.finishes[kind] || LOOK.finishes.gloss;
  const c = new THREE.Color(color || LOOK.defaultColor);
  const { material, tinted, ...rest } = d;
  if (material === "basic") return new THREE.MeshBasicMaterial({ color: c, toneMapped: false });
  const props = { ...rest, color: c, ...(tinted ? { attenuationColor: c } : {}) };
  return material === "physical" ? new THREE.MeshPhysicalMaterial(props) : new THREE.MeshStandardMaterial(props);
}

// ---------- camera shots: where the camera is for a progress p (0 at the start of the move, 1 at its end) ----------
const around = (t, r, h, a) => [t[0] + Math.sin(a * DEG) * r, t[1] + h, t[2] + Math.cos(a * DEG) * r];
export const shots = {
  /** The camera holds. */
  still: ({ position = [0, 1, 8], target = [0, 0, 0], fov } = {}) => () => ({ position, target, fov }),
  /** Round the target at one distance and height, from one angle to another (degrees; 0 is in front). */
  orbit: ({ radius = 8, height = 1, from = -25, to = 25, target = [0, 0, 0], fov } = {}) =>
    (p) => ({ position: around(target, radius, height, lerp(from, to, p)), target, fov }),
  /** Straight at the target, closing in (from and to are distances). */
  pushIn: ({ from = 10, to = 6, angle = 0, height = 0.6, target = [0, 0, 0], fov } = {}) =>
    (p) => ({ position: around(target, lerp(from, to, p), height, angle), target, fov }),
  /** Rising or sinking past the target, still looking at it (from and to are heights). */
  crane: ({ radius = 8, from = -0.5, to = 3, angle = 0, target = [0, 0, 0], fov } = {}) =>
    (p) => ({ position: around(target, radius, lerp(from, to, p), angle), target, fov }),
  /** From one place to another in a straight line, looking at one point (or from one point to another). */
  dolly: ({ from, to, target = [0, 0, 0], targetTo, fov }) =>
    (p) => ({ position: lerp3(from, to, p), target: targetTo ? lerp3(target, targetTo, p) : target, fov }),
  /** The lens changes, the camera stays (fields of view in degrees; smaller is closer). */
  zoom: ({ position = [0, 1, 8], target = [0, 0, 0], from = 30, to = 18 } = {}) => (p) => ({ position, target, fov: lerp(from, to, p) }),
};

/** One shot handing over to another: k = 0 is all a, 1 all b (give k from the profile: Spliced.motion.at("camera", ...)). */
export const between = (a, b, k) => (p) => {
  const A = a(p), B = b(p);
  const fov = A.fov !== undefined || B.fov !== undefined ? lerp(A.fov ?? B.fov, B.fov ?? A.fov, k) : undefined;
  return { position: lerp3(A.position, B.position, k), target: lerp3(A.target, B.target, k), fov };
};

/** Where a point on the stage lands in a width x height frame, in pixels from the top left, for a framing (shot(p)). */
export function onScreen(framing, point, width, height, fov = LOOK.rig.fov) {
  const cam = new THREE.PerspectiveCamera(framing.fov ?? fov, width / height, 0.1, 200);
  cam.position.set(...framing.position);
  cam.lookAt(...framing.target);
  cam.updateMatrixWorld();
  const v = new THREE.Vector3(...point).project(cam);
  return [((v.x + 1) / 2) * width, ((1 - v.y) / 2) * height];
}

// ---------- the film's clock ----------
/** Where the composition a node is in starts in the film: its own data-start and its hosts', added up. */
function filmStart(el) {
  let s = 0;
  for (let e = el.closest("[data-composition-id]"); e; e = e.parentElement) {
    const v = parseFloat(e.getAttribute("data-start"));
    if (!Number.isNaN(v)) s += v;
  }
  return s;
}

// ---------- the stage ----------
/** Every stage made on this page (Spliced.three waits for each to be ready before the render may start). */
export const stages = [];

/**
 * A three.js world on a canvas, lit like a studio, drawn for the film's time.
 * opts: light (studio | soft | night), ground (the floor's height, or true for 0: a floor that only shows shadows),
 * shadow (how dark, 0 to 1), background (a colour; leave out for a see-through canvas), fov, exposure,
 * width, height (pixels; default the canvas's composition), offset ([x, y] as fractions of the frame: the world drawn
 * that far right and down, to sit beside words), reach (how wide the key light casts shadows), timeline (the GSAP
 * timeline whose clock t is; default the canvas's composition's).
 */
export function stage(canvas, opts = {}) {
  const host = canvas.closest("[data-width]");
  const W = opts.width || +(host && host.getAttribute("data-width")) || canvas.width || 1920;
  const H = opts.height || +(host && host.getAttribute("data-height")) || canvas.height || 1080;
  const renderer = new THREE.WebGLRenderer({ canvas, antialias: true, alpha: true, preserveDrawingBuffer: true });
  renderer.setPixelRatio(1);
  renderer.setSize(W, H, false);
  renderer.toneMapping = THREE.NeutralToneMapping;   // keeps a palette's colours as they are
  renderer.toneMappingExposure = opts.exposure ?? 1;
  renderer.shadowMap.enabled = opts.ground !== undefined && opts.ground !== false;
  const scene = new THREE.Scene();
  if (opts.background) scene.background = new THREE.Color(opts.background);   // glass bends only what is on the stage

  const L = LOOK.lights[opts.light] || LOOK.lights.studio, R = LOOK.rig;
  const pmrem = new THREE.PMREMGenerator(renderer);
  scene.environment = pmrem.fromScene(new RoomEnvironment(), 0.04).texture;
  scene.environmentIntensity = L.env;
  scene.add(new THREE.HemisphereLight("#FFFFFF", R.hemiGround, L.hemi));
  const key = new THREE.DirectionalLight(L.keyColor, L.key);
  key.position.set(...R.keyPosition);
  const reach = opts.reach || 6;
  if (renderer.shadowMap.enabled) {
    key.castShadow = true;
    key.shadow.mapSize.set(2048, 2048);
    key.shadow.bias = -0.0004;
    key.shadow.normalBias = 0.02;
    Object.assign(key.shadow.camera, { left: -reach, right: reach, top: reach, bottom: -reach, near: 0.5, far: 40 });
    const floor = new THREE.Mesh(new THREE.PlaneGeometry(60, 60), new THREE.ShadowMaterial({ opacity: opts.shadow ?? R.shadow, transparent: true }));
    floor.rotation.x = -Math.PI / 2;
    floor.position.y = opts.ground === true ? 0 : +opts.ground || 0;
    floor.receiveShadow = true;
    scene.add(floor);
  }
  scene.add(key);
  const rim = new THREE.DirectionalLight(L.rimColor, L.rim);
  rim.position.set(...R.rimPosition);
  scene.add(rim);

  const camera = new THREE.PerspectiveCamera(opts.fov || R.fov, W / H, 0.1, 200);
  camera.position.set(0, 1, 8);
  camera.lookAt(0, 0, 0);
  if (opts.offset) camera.setViewOffset(W, H, -opts.offset[0] * W, -opts.offset[1] * H, W, H);

  const shadows = renderer.shadowMap.enabled;
  const frames = [], loads = [];
  let t = 0, ready = false;
  const st = {
    THREE, scene, camera, renderer, width: W, height: H,
    /** Put a three.js object (a mesh you made, a group) on the stage. */
    add(obj) {
      obj.traverse((o) => { if (o.isMesh) o.castShadow = o.receiveShadow = shadows; });
      scene.add(obj);
      return obj;
    },
    /** A mesh of a geometry in a finish: st.mesh(new THREE.SphereGeometry(0.5, 64, 32), "gloss", colors.accent). */
    mesh(geometry, kind = "gloss", color) {
      return st.add(new THREE.Mesh(geometry, finish(kind, color)));
    },
    /**
     * A .glb (or .gltf) in the film's folder, its longest side `size` units (default 2; null keeps the file's), stood on
     * its base at the origin (anchor "center" centres it). finish and color dress it all, except its screen; screen:
     * {part, src} puts a picture on a part by its name. Resolves to {object, at(t), clips, parts}: move `object`, and
     * call at(t) with seconds into its animation (clip: one by name, "all", or "none"; default the first).
     */
    model(src, o = {}) {
      const p = (async () => {
        const gltf = await new GLTFLoader().setMeshoptDecoder(MeshoptDecoder).loadAsync(src);
        const root = clone(gltf.scene);
        const keep = new Set();
        if (o.screen) {
          const part = root.getObjectByName(o.screen.part);
          if (!part) throw new Error(`${src} has no part called "${o.screen.part}"`);
          const tex = await new THREE.TextureLoader().loadAsync(o.screen.src);
          tex.flipY = false;   // glTF's UVs start at the top left
          tex.colorSpace = THREE.SRGBColorSpace;
          const m = new THREE.MeshBasicMaterial({ map: tex, toneMapped: false });
          part.traverse((x) => { if (x.isMesh) { x.material = m; keep.add(x); } });
        }
        const dress = o.finish ? finish(o.finish, o.color) : null;
        const parts = [];
        root.traverse((x) => {
          if (!x.isMesh) return;
          if (x.name) parts.push(x.name);
          if (dress && !keep.has(x)) x.material = dress;
        });
        let mixer = null;
        if (gltf.animations.length && o.clip !== "none") {
          mixer = new THREE.AnimationMixer(root);
          const want = o.clip === "all" ? gltf.animations : [o.clip ? gltf.animations.find((a) => a.name === o.clip) : gltf.animations[0]];
          if (!want[0]) throw new Error(`${src} has no clip "${o.clip}"; its clips are ${gltf.animations.map((a) => a.name).join(", ")}`);
          want.forEach((a) => mixer.clipAction(a).play());
        }
        const object = st.add(fitted(root, o.size === undefined ? 2 : o.size, o.anchor));
        return { object, parts, clips: gltf.animations.map((a) => a.name), at: (s) => { if (mixer) mixer.setTime(Math.max(0, s)); } };
      })();
      loads.push(p);
      return p;
    },
    /**
     * An SVG in the film's folder made solid: its filled shapes extruded (depth and bevel as fractions of its width),
     * `size` wide (default 2), centred on the origin, each shape in its own fill unless color is set, in a finish
     * (default gloss). Resolves to {object}.
     */
    solid(src, o = {}) {
      const p = (async () => {
        const svg = await new SVGLoader().loadAsync(src);
        const shapes = [];
        for (const path of svg.paths) {
          if ((path.userData && path.userData.style && path.userData.style.fill) === "none") continue;
          for (const shape of path.toShapes()) shapes.push({ shape, fill: path.color });
        }
        if (!shapes.length) throw new Error(`${src} has no filled shapes to make solid (outline its strokes first)`);
        const box = new THREE.Box2();
        shapes.forEach(({ shape }) => shape.getPoints().forEach((q) => box.expandByPoint(q)));
        const width = Math.max(box.max.x - box.min.x, box.max.y - box.min.y) || 1;
        const depth = (o.depth ?? 0.08) * width, bevel = (o.bevel ?? 0.012) * width;
        const inner = new THREE.Group();
        for (const { shape, fill } of shapes) {
          const g = new THREE.ExtrudeGeometry(shape, { depth, bevelEnabled: bevel > 0, bevelThickness: bevel, bevelSize: bevel * 0.8, bevelSegments: 5, curveSegments: 24 });
          inner.add(new THREE.Mesh(g, finish(o.finish || "gloss", o.color || "#" + fill.getHexString(THREE.SRGBColorSpace))));
        }
        const c = box.getCenter(new THREE.Vector2());
        inner.position.set(-c.x, -c.y, -depth / 2);
        const flip = new THREE.Group();
        flip.add(inner);
        flip.scale.set(1, -1, 1);   // SVG's y runs down the page
        const object = new THREE.Group();
        object.add(flip);
        object.scale.setScalar((o.size || 2) / width);
        return { object: st.add(object) };
      })();
      loads.push(p);
      return p;
    },
    /** Where to look and how far away to stand to see an object whole: {target, distance, size}. */
    fit(object, margin = 1.1) {
      const box = new THREE.Box3().setFromObject(object);
      const s = box.getSize(new THREE.Vector3()), c = box.getCenter(new THREE.Vector3());
      const r = s.length() / 2;
      return { target: [c.x, c.y, c.z], distance: (r / Math.sin(((camera.fov || R.fov) / 2) * DEG)) * margin, size: [s.x, s.y, s.z] };
    },
    /** Put the camera where a framing says (a shot at a progress: shots.orbit({...})(p)). */
    shot(framing) {
      camera.position.set(...framing.position);
      if (framing.fov !== undefined && camera.fov !== framing.fov) {
        camera.fov = framing.fov;
        camera.updateProjectionMatrix();
      }
      camera.lookAt(...framing.target);
      return framing;
    },
    /** Where a point lands on this stage's frame for the camera as it is now, in pixels. */
    onScreen(point) {
      camera.updateMatrixWorld();
      const v = new THREE.Vector3(...point).project(camera);
      return [((v.x + 1) / 2) * W, ((1 - v.y) / 2) * H];
    },
    /** fn(t, st) sets up the world for t seconds into the composition, before each frame is drawn. A frame function
     * that returns false skips drawing (its part of the film isn't on screen). */
    frame(fn) {
      frames.push(fn);
      return st;
    },
    /** Draw the world at t (the clock does this; call it yourself only in a test). */
    render(at) {
      t = at;
      if (!ready) return;
      let draw = !frames.length;
      for (const fn of frames) draw = fn(t, st) !== false || draw;
      if (draw) renderer.render(scene, camera);
    },
    /** Resolves once every model and SVG asked for so far is in, and the first frame is drawn. */
    ready() {
      return Promise.all(loads).then(() => { ready = true; st.render(clock()); });
    },
  };

  // the clock: a render seeks with hf-seek (callbacks off); Build's preview and playback move the GSAP timeline
  const comp = canvas.closest("[data-composition-id]");
  const start = filmStart(canvas);
  const timeline = () => opts.timeline || (comp && window.__timelines && window.__timelines[comp.getAttribute("data-composition-id")]);
  const clock = () => { const tl = timeline(); return tl ? tl.time() : t; };
  // A seek's own time is the film's; the composition's timeline holds its own (HyperFrames seeks it in the same step), so
  // draw from the timeline once the seek is done (waitUntil: the frame isn't taken before), else from the film's time.
  window.addEventListener("hf-seek", (e) => {
    const g = Number(e.detail && e.detail.time) || 0;
    const draw = () => { const tl = timeline(); st.render(tl ? tl.time() : g - start); };
    if (e.detail && typeof e.detail.waitUntil === "function") e.detail.waitUntil(Promise.resolve().then(draw));
    else draw();
  });
  const hook = () => {
    const tl = timeline();
    if (!tl) return false;
    if (!tl.__splicedStages) {   // one tween a timeline, drawing every stage on it
      tl.__splicedStages = [];
      const d = +(comp && comp.getAttribute("data-duration")) || tl.duration() || 1;
      tl.to({}, { duration: d, ease: "none", onUpdate: () => tl.__splicedStages.forEach((x) => x.render(tl.time())) }, 0);
    }
    tl.__splicedStages.push(st);
    return true;
  };
  if (!hook()) setTimeout(hook, 0);   // a composition's timeline registered after this script
  stages.push(st);
  return st;
}

/** The object scaled so its longest side is `size` (null: as it is), stood on its base at the origin, or centred. */
function fitted(root, size, anchor) {
  const holder = new THREE.Group();
  holder.add(root);
  const box = new THREE.Box3().setFromObject(holder);
  const s = box.getSize(new THREE.Vector3()), c = box.getCenter(new THREE.Vector3());
  holder.position.set(-c.x, anchor === "center" ? -c.y : -box.min.y, -c.z);
  const out = new THREE.Group();
  out.add(holder);
  if (size !== null) out.scale.setScalar(size / (Math.max(s.x, s.y, s.z) || 1));
  return out;
}
