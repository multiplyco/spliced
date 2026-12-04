// Specimen for the kit's 3D (src/lib/three, docs/THREE.md): composition "Specimen-3D" (8 s, 30 fps). A model with its
// own animation and a picture on its screen, an SVG made solid, every finish, the studio light and a camera that moves on
// the profile's camera role, with 2D labels that follow the 3D objects. Its stage has a background, so the glass has
// something to bend. The visual reference for THREE.md, not a film.
import React from 'react';
import {AbsoluteFill, useCurrentFrame, useVideoConfig} from 'remotion';
import {display, ui} from './type';
import {motion, clamp01} from '../lib/motion';
import {Stage3D, Camera, shots, onScreen, Model, Extruded, Finish, FINISHES, type Vec3} from '../lib/three';

const INK = '#0B152B', MUTED = 'rgba(11,21,43,0.5)', ACCENT = '#5B47E0', BG = '#F5F3EF';
export const THREE_SECONDS = 8;
const FLOOR = -1.1;

const COLOR: Record<string, string> = {metal: '#C9CED6', brushed: '#C9CED6', glass: '#EEF3FF', frosted: '#F2F4F8'};
const BALL = 0.22;
const ballAt = (i: number): Vec3 => [-1.75 + i * 0.5, FLOOR + BALL, 1.9];

const Label: React.FC<{at: [number, number]; children: React.ReactNode; size?: number; color?: string}> = ({at, children, size = 18, color = MUTED}) => (
  <div style={{position: 'absolute', left: at[0], top: at[1], transform: 'translateX(-50%)', font: `500 ${size}px ${ui}`, color, whiteSpace: 'nowrap'}}>{children}</div>
);

export const ThreeSpecimen: React.FC = () => {
  const f = useCurrentFrame(), {fps, width, height} = useVideoConfig();
  const t = f / fps;
  const m = motion('soft');
  const shot = shots.orbit({radius: 12, height: 1.6, from: -14, to: 14, target: [0, -0.1, 0]});
  const framing = shot(m.camera(t, 0.2, 7));
  const at = (p: Vec3, dy = 0): [number, number] => {
    const [x, y] = onScreen(framing, p, width, height);
    return [x, y + dy];
  };
  const k = clamp01((t - 0.1) / 0.5);
  return (
    <AbsoluteFill style={{background: BG}}>
      <Stage3D light="studio" ground={FLOOR} background={BG}>
        <Camera shot={shot} p={m.camera(t, 0.2, 7)} />
        <Model src="3d/kit/device.glb" clip="Turn" t={t} size={2.3} position={[-3.1, FLOOR, -0.4]} screen={{mesh: 'Screen', src: '3d/kit/screen.png'}} />
        <Extruded src="3d/kit/mark.svg" size={1.9} position={[3.1, 0.15, -0.4]} rotation={[0.18, -0.5 + (t / THREE_SECONDS) * Math.PI, 0]} />
        {FINISHES.map((kind, i) => (
          <mesh key={kind} position={ballAt(i)} castShadow receiveShadow>
            <sphereGeometry args={[BALL, 64, 32]} />
            <Finish kind={kind} color={COLOR[kind] ?? ACCENT} />
          </mesh>
        ))}
      </Stage3D>
      <div style={{position: 'absolute', left: 120, top: 84, font: `500 22px ${ui}`, letterSpacing: '0.14em', textTransform: 'uppercase', color: MUTED, opacity: k}}>3D · lib/three</div>
      <div style={{position: 'absolute', left: 120, top: 120, font: `500 76px ${display}`, letterSpacing: '-0.035em', color: INK, opacity: k}}>On the film's clock</div>
      {FINISHES.map((kind, i) => (
        <Label key={kind} at={at([ballAt(i)[0], FLOOR, ballAt(i)[2]], 14)}>{kind}</Label>
      ))}
      <Label at={at([-3.1, FLOOR + 2.45, -0.4], -40)} color={INK}>Model: its own clip at film time, a picture on its Screen</Label>
      <Label at={at([3.1, 1.25, -0.4], -40)} color={INK}>Extruded: an SVG made solid</Label>
    </AbsoluteFill>
  );
};
