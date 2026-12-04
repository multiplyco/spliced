// Finishes: what a 3D surface is made of. A film names a finish and a colour from its profile's palette, never a
// hand-tuned material, so every object in a film reads as one set:
//
//   const {colors} = profileTokens('acme');
//   <mesh><sphereGeometry /><Finish kind="gloss" color={colors.accent} /></mesh>
//   <Model src="..." finish="clay" color={colors.paper} />      // a whole model in one finish
//
// The finishes are data (look.json), the same data HyperFrames films read (their kit/3d.js), so a finish looks the
// same in either engine.
import React, {useEffect, useMemo} from 'react';
import * as THREE from 'three';
import LOOK from './look.json';

/** clay: soft, no shine (mock-ups, friendly shapes). matte: a little sheen. gloss: lacquered plastic with a clear coat.
 * metal: polished. brushed: satin metal. glass: clear, bends what is behind it. frosted: milky glass. glow: lit from
 * within, untouched by light (screens, LEDs, accents). */
export type FinishKind = 'clay' | 'matte' | 'gloss' | 'metal' | 'brushed' | 'glass' | 'frosted' | 'glow';
export const FINISHES = Object.keys(LOOK.finishes) as FinishKind[];

type FinishData = {material: string; tinted?: boolean; [k: string]: unknown};

/** A new material for a finish in a colour. Dispose of it when done (the Finish component does). */
export const finish = (kind: FinishKind, color = LOOK.defaultColor): THREE.Material => {
  const {material, tinted, ...rest} = (LOOK.finishes as Record<string, FinishData>)[kind] ?? LOOK.finishes.gloss;
  const c = new THREE.Color(color);
  const props = {...rest, color: c, ...(tinted ? {attenuationColor: c} : {})};
  if (material === 'basic') return new THREE.MeshBasicMaterial({color: c, toneMapped: false});
  if (material === 'physical') return new THREE.MeshPhysicalMaterial(props);
  return new THREE.MeshStandardMaterial(props);
};

/** A finish as a mesh's material: <mesh><boxGeometry /><Finish kind="metal" color={colors.ink} /></mesh>. */
export const Finish: React.FC<{kind: FinishKind; color?: string}> = ({kind, color}) => {
  const material = useMemo(() => finish(kind, color), [kind, color]);
  useEffect(() => () => material.dispose(), [material]);
  return <primitive object={material} attach="material" />;
};
