// A 3D model on the stage: a .glb (or .gltf) file, from Blender or anywhere else, under remotion/public/.
//
//   <Model src="films/<slug>/models/phone.glb" t={t - cue} clip="Open" size={3}
//          screen={{mesh: 'Screen', src: 'films/<slug>/ui/inbox.png'}} rotation-y={m.move(t, cue) * 0.6} />
//
// - The model is scaled so its longest side is `size` scene units and stood on its base at its origin (anchor), so a
//   file in centimetres and one in metres land the same. size={null} keeps the file's own units and origin.
// - Animation made in Blender (actions, exported as glTF animations) plays at the film's time: `t` is seconds into it,
//   so a render, a still and a scrub all show the same pose. `clip` picks one by name ('all' plays every clip at once).
// - `screen` puts a picture or a clip on a part of the model by its name in Blender (a phone's screen, a billboard).
// - `finish` and `color` dress the whole model in one of the kit's finishes; leave them out to keep its own materials.
// `spliced model <file>` says what a file holds: its parts by name, its clips and their lengths, and what would render slowly.
import React, {useLayoutEffect, useMemo} from 'react';
import {useLoader, type ThreeElements} from '@react-three/fiber';
import {useOffthreadVideoTexture} from '@remotion/three';
import {staticFile} from 'remotion';
import * as THREE from 'three';
import {GLTFLoader} from 'three/addons/loaders/GLTFLoader.js';
import {clone as cloneWithBones} from 'three/addons/utils/SkeletonUtils.js';
import {MeshoptDecoder} from 'three/addons/libs/meshopt_decoder.module.js';
import {finish as makeFinish, type FinishKind} from './finish';

export type ModelProps = Omit<ThreeElements['group'], 'children'> & {
  /** The file, as a path under remotion/public/ (films/<slug>/models/x.glb). */
  src: string;
  /** Seconds into the model's own animation; leave out for its rest pose. */
  t?: number;
  /** Which animation to play, by its name in the file (default the first); 'all' plays every one. */
  clip?: string;
  /** Its longest side, in scene units (default 2); null keeps the file's own size and origin. */
  size?: number | null;
  /** Where the model's origin goes: the middle of its base (default; it stands on y = 0) or its centre. */
  anchor?: 'base' | 'center';
  finish?: FinishKind;
  color?: string;
  /** A picture (.png, .jpg, .webp) or a clip (.mp4, .webm, .mov) shown on the part of the model with this name. */
  screen?: {mesh: string; src: string};
  /** Whether it casts and receives shadows (default true). */
  shadows?: boolean;
};

const partNames = (root: THREE.Object3D) => {
  const names: string[] = [];
  root.traverse((o) => {
    if (o.name && (o as THREE.Mesh).isMesh) names.push(o.name);
  });
  return names;
};

const findPart = (root: THREE.Object3D, name: string, src: string) => {
  const part = root.getObjectByName(name);
  if (!part) throw new Error(`${src} has no part called "${name}"; its parts are: ${partNames(root).join(', ') || 'none named'}`);
  return part;
};

/** Show a texture on a part (and the meshes under it), unlit, so a screen reads as its own pixels. */
const useScreen = (root: THREE.Object3D, name: string, src: string, texture: THREE.Texture | null) => {
  useLayoutEffect(() => {
    if (!texture) return;
    const part = findPart(root, name, src);
    texture.flipY = false;   // glTF's UVs start at the top left
    texture.colorSpace = THREE.SRGBColorSpace;
    const material = new THREE.MeshBasicMaterial({map: texture, toneMapped: false});
    const was: [THREE.Mesh, THREE.Material | THREE.Material[]][] = [];
    part.traverse((o) => {
      const mesh = o as THREE.Mesh;
      if (mesh.isMesh) {
        was.push([mesh, mesh.material]);
        mesh.material = material;
      }
    });
    return () => {
      was.forEach(([mesh, m]) => (mesh.material = m));
      material.dispose();
    };
  }, [root, name, src, texture]);
};

const PictureScreen: React.FC<{root: THREE.Object3D; mesh: string; src: string; model: string}> = ({root, mesh, src, model}) => {
  const texture = useLoader(THREE.TextureLoader, staticFile(src));
  useScreen(root, mesh, model, texture);
  return null;
};

const ClipScreen: React.FC<{root: THREE.Object3D; mesh: string; src: string; model: string}> = ({root, mesh, src, model}) => {
  const texture = useOffthreadVideoTexture({src: staticFile(src)});
  useScreen(root, mesh, model, texture);
  return null;
};

const CLIP = /\.(mp4|webm|mov|m4v)$/i;

export const Model: React.FC<ModelProps> = ({src, t, clip, size = 2, anchor = 'base', finish, color, screen, shadows = true, ...group}) => {
  const gltf = useLoader(GLTFLoader, staticFile(src), (loader) => {
    loader.setMeshoptDecoder(MeshoptDecoder);   // a file Blender (or gltfpack) compressed with meshopt
  });

  // A copy per use, so one file can be on the stage twice; bones are copied with their skin.
  const {root, scale, offset} = useMemo(() => {
    const root = cloneWithBones(gltf.scene);
    root.traverse((o) => {
      const mesh = o as THREE.Mesh;
      if (mesh.isMesh) {
        mesh.castShadow = shadows;
        mesh.receiveShadow = shadows;
      }
    });
    if (size === null) return {root, scale: 1, offset: new THREE.Vector3()};
    const box = new THREE.Box3().setFromObject(root);
    const dims = box.getSize(new THREE.Vector3());
    const longest = Math.max(dims.x, dims.y, dims.z) || 1;
    const centre = box.getCenter(new THREE.Vector3());
    const offset = new THREE.Vector3(-centre.x, anchor === 'base' ? -box.min.y : -centre.y, -centre.z);
    return {root, scale: size / longest, offset};
  }, [gltf, size, anchor, shadows]);

  // One finish over the whole model, when asked, except its screen; its own materials come back when the finish goes.
  const screenPart = screen?.mesh;
  useLayoutEffect(() => {
    if (!finish) return;
    const material = makeFinish(finish, color);
    const keep = new Set<THREE.Object3D>();
    root.getObjectByName(screenPart ?? '')?.traverse((o) => keep.add(o));
    const was: [THREE.Mesh, THREE.Material | THREE.Material[]][] = [];
    root.traverse((o) => {
      const mesh = o as THREE.Mesh;
      if (mesh.isMesh && !keep.has(mesh)) {
        was.push([mesh, mesh.material]);
        mesh.material = material;
      }
    });
    return () => {
      was.forEach(([mesh, m]) => (mesh.material = m));
      material.dispose();
    };
  }, [root, finish, color, screenPart]);

  const mixer = useMemo(() => {
    if (!gltf.animations.length) {
      if (clip && clip !== 'all') throw new Error(`${src} has no animations, so there is no clip "${clip}"`);
      return null;
    }
    const mixer = new THREE.AnimationMixer(root);
    const wanted = clip === 'all' ? gltf.animations : [clip ? gltf.animations.find((c) => c.name === clip) : gltf.animations[0]];
    if (!wanted[0]) throw new Error(`${src} has no clip "${clip}"; its clips are: ${gltf.animations.map((c) => c.name).join(', ')}`);
    wanted.forEach((c) => mixer.clipAction(c!).play());
    return mixer;
  }, [gltf, root, clip, src]);

  useLayoutEffect(() => {
    mixer?.setTime(Math.max(0, t ?? 0));
  }, [mixer, t]);
  useLayoutEffect(() => () => {
    mixer?.stopAllAction();
  }, [mixer]);

  return (
    <group {...group}>
      <group scale={scale}>
        <group position={offset}>
          <primitive object={root} />
        </group>
      </group>
      {screen ? (CLIP.test(screen.src)
        ? <ClipScreen root={root} mesh={screen.mesh} src={screen.src} model={src} />
        : <PictureScreen root={root} mesh={screen.mesh} src={screen.src} model={src} />) : null}
    </group>
  );
};
