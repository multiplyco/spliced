// The "model" scenes of a film built from film.json: each one a stage of the film kit's 3D (kit/3d.js, which the
// compiler writes into the film), inlined into index.html by hf.py. The page's state script holds each scene's setup
// (window.__spliced3d.scenes) and its camera curve, the profile's camera role (window.__spliced3d.ease); the stage
// keeps the film's clock (a render's hf-seek, the preview's timeline), and this sets each scene's frame from it.
import { stage, shots } from "spliced/3d.js";

const S = window.__spliced3d;
const clamp01 = (x) => Math.max(0, Math.min(1, x));

async function build(id, c) {
  const st = stage(document.getElementById("gl3d-" + id), { light: c.light, ground: 0, background: c.background || undefined,
    offset: c.offset || undefined, width: c.w, height: c.h });
  const thing = c.kind === "svg"
    ? await st.solid(c.src, { finish: c.finish || "gloss", color: c.color || undefined })
    : await st.model(c.src, { finish: c.finish || undefined, color: c.color || undefined, clip: c.clip || undefined, screen: c.screen || undefined });
  const o = thing.object;
  if (c.kind === "svg") {   // made solid around its middle: stood on the floor like a model
    const b = new st.THREE.Box3().setFromObject(o);
    o.position.y -= b.min.y;
  }
  const { target, distance: d } = st.fit(o, c.side ? 1.25 : 1.05);
  const front = (h) => shots.still({ position: [target[0], target[1] + h, target[2] + d], target });
  const shot = {
    still: front(d * 0.12), turntable: front(d * 0.12),
    "push-in": shots.pushIn({ from: d * 1.35, to: d * 0.95, height: d * 0.1, target }),
    crane: shots.crane({ radius: d, from: -d * 0.05, to: d * 0.45, target }),
  }[c.shot] || shots.orbit({ radius: d, height: d * 0.15, from: -25, to: 25, target });
  st.frame((t) => {
    const local = t - c.start;
    if (local < -0.05 || local > c.dur + 1.5) return false;   // not on screen: nothing to draw
    st.shot(shot(S.ease[id](clamp01(local / c.dur))));
    o.rotation.y = c.shot === "turntable" ? (Math.max(0, local) / c.dur) * Math.PI * 2 : 0;   // a turntable: one even turn a scene
    if (thing.at) thing.at(Math.max(0, local));
  });
  await st.ready();
}

Promise.all(Object.entries(S.scenes).map(([id, c]) => build(id, c).catch((e) => {
  console.error(`Spliced 3D: scene ${id}: ${c.src} couldn't be shown: ${e && e.message ? e.message : e}`);
}))).then(() => { S.finished = true; S.done(); });
