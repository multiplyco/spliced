# 3D in a film

Real 3D, made in code with three.js and rendered frame by frame on the film's clock: `src/lib/three`. The composition
`Specimen-3D` shows every part (`npx remotion still src/index.ts Specimen-3D out/3d.png --frame=120`). Read this
page when a beat needs an object, a logo or a product in space; skip it otherwise.

## When to use it

- **An object turns, opens, catches the light**: a product, a device, a card, a coin, a box. 3D sells material and
  scale in a way a flat picture can't.
- **A logo or mark made solid** for an opener or an end card (`Extruded`, from the profile's own SVG logo).
- **A UI on a device in space**: a screen render on a phone or laptop model, the camera moving round it.
- **A whole film in 3D**, when the brief asks for one: one `Stage3D` across the composition, every object in it, the
  camera travelling from shot to shot with `between`. There is no limit on objects or shots.
- In a mostly flat film, not for what 2D does as well (a flat card, a chart, words): a 3D shot costs render time and
  holds the eye, so it lands hardest where the story turns.

## The parts

```tsx
import {Stage3D, Camera, shots, onScreen, Model, Extruded, Finish} from '../../lib/three';

const m = motion('acme'), {colors, logo} = profileTokens('acme');

<Stage3D light="studio" ground={-1}>                                     // the canvas, the light, a floor for shadows
  <Camera shot={shots.orbit({radius: 9, from: -30, to: 15})} p={m.camera(t, cue, 3)} />
  <Model src="films/<slug>/models/phone.glb" t={t - cue} clip="Open"     // a .glb, its own animation at film time
         screen={{mesh: 'Screen', src: 'films/<slug>/ui/inbox.png'}} />  // a picture or clip on a named part
  <Extruded src={logo!} size={3} finish="gloss" position={[0, 1, 0]} />   // an SVG made solid
  <mesh position={[2, -0.6, 0]} castShadow>
    <sphereGeometry args={[0.4, 64, 32]} />
    <Finish kind="metal" color={colors.ink} />                           // a material by name, a colour from the palette
  </mesh>
</Stage3D>
```

- **`Stage3D`**: a three.js canvas the size of the film. `light`: `studio` (key, rim and a soft room: products and
  logos), `soft` (even, shadowless: friendly UI), `night` (dim room, strong cool rim: dark stages). `ground` is the
  height of a floor that shows only shadows. The canvas is transparent, so the film's own background, glow and grain
  show behind; `background` makes it solid. `fov` is the lens (30 by default: a long product lens). Put 2D (words,
  callouts) in the scene's own layers above or below it, as with any other element.
- **`Camera` and `shots`**: `still`, `orbit` (a turntable is `from: 0, to: 360`), `pushIn`, `crane`, `dolly`,
  `zoom`; `between(a, b, k)` hands one shot to another. A shot takes a progress `p`, and `p` comes from the profile:
  `m.camera(t, cue, seconds)` for a camera move, so it eases like every other camera move in the film. Never ease it
  by hand (`npm run check:motion`). A turntable that never stops is linear time: `p = (t - cue) / seconds`.
- **`onScreen(shot(p), [x, y, z], width, height)`**: where a 3D point lands in the frame, in pixels. Pin a word, a
  callout or a line to an object that moves (the specimen's labels do this).
- **Objects move from the profile too**: `rotation-y={m.move(t, cue) * Math.PI}`, `scale={m.enter(t, cue)}`,
  `position-y={m.idle(t, 1).y * 0.01}`. Scene units are about a metre; a model is 2 units long by default.
- **`Finish`**: `clay`, `matte`, `gloss`, `metal`, `brushed`, `glass`, `frosted`, `glow`. Colours come from the
  profile's palette (`profileTokens('<profile>').colors`), never a hex typed into the film. One or two finishes a
  film; the same finish on every object of a kind.
- **`Extruded`**: filled shapes of an SVG, given depth and a rounded edge (`depth`, `bevel` are fractions of its
  width). Each shape keeps its fill unless `color` is set. Strokes are ignored: outline them first.

## Models from Blender

1. **Model in Blender, in metres, facing -Y** (Blender's front view looks at the front). Apply scale (Ctrl+A >
   Scale). Name every part you will address: the screen `Screen`, a lid `Lid`.
2. **A screen** is a separate part with UVs that fill the image: a plane, unwrapped so its UVs cover 0 to 1. If the
   picture shows mirrored or upside down, fix the part's UVs in Blender (UV Editor: rotate or flip them), never in
   the film.
3. **Animation** is actions (keyframes on objects, bones or shape keys), one action per clip, named for what it does
   (`Open`, `Spin`). In a film, `clip="Open"` with `t={t - cue}` plays it from the cue; clips loop past their end.
   Prefer moving the whole object from the film (rotation, position from the profile) and keep Blender's animation
   for what only Blender can do: a hinge, bones, a shape that changes.
4. **Export**: File > Export > glTF 2.0. Format **glTF Binary (.glb)**; Include: Selected Objects if the scene holds
   more, Cameras and Punctual Lights off (the stage has its own); Transform: +Y Up; Data > Mesh: Apply Modifiers,
   UVs, Normals; Data > Compression **off** (Draco won't load); Animation on, Mode Actions.
5. **Put it under `remotion/public/films/<slug>/models/`** (a model several films share: `remotion/public/models/`).
   Then `spliced model <file>` says what it holds: its parts by name, its clips and their seconds, its size, and
   anything that won't load or will render slowly, with the fix. Read that, never the file.
6. **Budget**: under about 1.5 million triangles and 2048 px textures (Decimate in Blender; bake big textures at
   2K). A model that loads slowly makes every frame slow.

Materials come across as Blender's Principled BSDF: base colour, metallic, roughness, normal maps, emission, glass
(transmission) and clear coat. Node setups beyond that (procedural textures, custom shader nodes) don't export:
bake them to textures first, or dress the model in a kit finish (`<Model finish="clay" color={colors.paper} />`).

## Look

- Light from the kit, not per shot: one `light` for the whole film.
- Glass and frosted bend only what is on the stage. On a transparent stage they show white: give the stage a
  `background`, or put something 3D behind them.
- Keep the camera's moves slow and few: an orbit of 30 to 45 degrees over a beat, a push-in of a third.
- Check a 3D beat as stills first (`npx remotion still ... --frame=N`) at the start, middle and end of its move, then
  render the beat. 3D frames cost more than 2D: render drafts at the default half size.

## Determinism

Everything on the stage is set from film time, so a frame renders the same in a still, a scrub and a render. Never
use a clock (`Date.now()`, `performance.now()`), `useFrame` deltas or random numbers without a seed. A model, a
texture or an SVG is waited for before a frame is taken, so files must be in `public/` (no URLs).
