// The 3D stage: a three.js canvas the size of the film, lit like a studio, that renders one exact frame per film frame.
//
//   <Stage3D light="studio" ground={-1}>
//     <Camera shot={shots.orbit({radius: 8})} p={m.camera(t, cue, 4)} />
//     <Model src="films/<slug>/models/cup.glb" t={t - cue} />
//   </Stage3D>
//
// Built on @remotion/three: Remotion advances the scene once per frame and waits for models and textures to load, so a
// render never shows a half-loaded scene. Everything in it is driven by film time (props), never by a clock.
// The canvas is transparent unless `background` is set, so the film's own stage (its colour, glow, grain) shows behind.
import React, {useLayoutEffect} from 'react';
import {ThreeCanvas} from '@remotion/three';
import {useThree} from '@react-three/fiber';
import {useVideoConfig} from 'remotion';
import * as THREE from 'three';
import {RoomEnvironment} from 'three/addons/environments/RoomEnvironment.js';

/** How the stage is lit. studio: a key from the upper left, a rim behind, a soft room around (products, logos).
 * soft: even, shadowless light from everywhere (UI, friendly objects). night: a dim room and a strong cool rim (dark stages). */
export type Light = 'studio' | 'soft' | 'night';

const LIGHTS: Record<Light, {env: number; hemi: number; key: number; rim: number; keyColor: string; rimColor: string}> = {
  studio: {env: 0.8, hemi: 0.25, key: 2.4, rim: 1.6, keyColor: '#FFF6EC', rimColor: '#E8F0FF'},
  soft: {env: 1.15, hemi: 0.6, key: 0.9, rim: 0.4, keyColor: '#FFFFFF', rimColor: '#FFFFFF'},
  night: {env: 0.22, hemi: 0.08, key: 1.1, rim: 3.2, keyColor: '#FFE2C4', rimColor: '#9EC2FF'},
};

/** A neutral room as the environment: what metal, gloss and glass reflect. Built in code, so nothing is fetched. */
const Room: React.FC<{intensity: number}> = ({intensity}) => {
  const gl = useThree((s) => s.gl);
  const scene = useThree((s) => s.scene);
  useLayoutEffect(() => {
    const pmrem = new THREE.PMREMGenerator(gl);
    const room = new RoomEnvironment();
    const env = pmrem.fromScene(room, 0.04).texture;
    scene.environment = env;
    scene.environmentIntensity = intensity;
    return () => {
      scene.environment = null;
      env.dispose();
      pmrem.dispose();
      room.dispose();
    };
  }, [gl, scene, intensity]);
  return null;
};

const Rig: React.FC<{light: Light; shadows: boolean; reach: number}> = ({light, shadows, reach}) => {
  const L = LIGHTS[light];
  return (
    <>
      <Room intensity={L.env} />
      <hemisphereLight args={['#FFFFFF', '#7A7A80', L.hemi]} />
      <directionalLight
        position={[-4, 7, 5]}
        intensity={L.key}
        color={L.keyColor}
        castShadow={shadows}
        shadow-mapSize={[2048, 2048]}
        shadow-bias={-0.0004}
        shadow-normalBias={0.02}
        shadow-camera-left={-reach}
        shadow-camera-right={reach}
        shadow-camera-top={reach}
        shadow-camera-bottom={-reach}
        shadow-camera-near={0.5}
        shadow-camera-far={40}
      />
      <directionalLight position={[5, 3, -6]} intensity={L.rim} color={L.rimColor} />
    </>
  );
};

/** A floor that shows only the shadows that fall on it, so the object sits on the film's own background. */
const ShadowFloor: React.FC<{y: number; opacity: number}> = ({y, opacity}) => (
  <mesh rotation-x={-Math.PI / 2} position-y={y} receiveShadow>
    <planeGeometry args={[60, 60]} />
    <shadowMaterial transparent opacity={opacity} />
  </mesh>
);

export type Stage3DProps = {
  children?: React.ReactNode;
  /** How the stage is lit (default studio). */
  light?: Light;
  /** The height of the floor shadows fall on, in scene units; leave it out for no floor. */
  ground?: number;
  /** How dark the floor's shadow is, 0 to 1 (default 0.28). */
  shadow?: number;
  /** A solid background colour; leave it out to see the film's own stage through the canvas. */
  background?: string;
  /** The camera's lens, as a vertical field of view in degrees (default 30: product-shot long lens). */
  fov?: number;
  /** Overall brightness (default 1). */
  exposure?: number;
  /** Half the width of the area the key light casts shadows in, in scene units (default 6). Raise for big scenes. */
  reach?: number;
  /** Width and height in pixels when the stage is a box inside a scene; default the whole film. */
  width?: number;
  height?: number;
  style?: React.CSSProperties;
};

export const Stage3D: React.FC<Stage3DProps> = ({
  children, light = 'studio', ground, shadow = 0.28, background, fov = 30, exposure = 1, reach = 6, width, height, style,
}) => {
  const video = useVideoConfig();
  const w = width ?? video.width, h = height ?? video.height;
  const shadows = ground !== undefined;
  return (
    <ThreeCanvas
      width={w}
      height={h}
      style={{position: 'absolute', left: 0, top: 0, ...style}}
      shadows={shadows}
      dpr={[0.5, 2]}
      gl={{antialias: true, alpha: true, preserveDrawingBuffer: true}}
      camera={{fov, near: 0.1, far: 200, position: [0, 1, 8]}}
      onCreated={({gl}) => {
        // Neutral tone mapping keeps a palette's colours as they are (ACES would shift and desaturate them).
        gl.toneMapping = THREE.NeutralToneMapping;
        gl.toneMappingExposure = exposure;
      }}
    >
      {background ? <color attach="background" args={[background]} /> : null}
      <Rig light={light} shadows={shadows} reach={reach} />
      {shadows ? <ShadowFloor y={ground} opacity={shadow} /> : null}
      {children}
    </ThreeCanvas>
  );
};
