// Finishes: what a 3D surface is made of. A film names a finish and a colour from its profile's palette, never a
// hand-tuned material, so every object in a film reads as one set:
//
//   const {colors} = profileTokens('acme');
//   <mesh><sphereGeometry /><Finish kind="gloss" color={colors.accent} /></mesh>
//   <Model src="..." finish="clay" color={colors.paper} />      // a whole model in one finish
import React, {useEffect, useMemo} from 'react';
import * as THREE from 'three';

/** clay: soft, no shine (mock-ups, friendly shapes). matte: a little sheen. gloss: lacquered plastic with a clear coat.
 * metal: polished. brushed: satin metal. glass: clear, bends what is behind it. frosted: milky glass. glow: lit from
 * within, untouched by light (screens, LEDs, accents). */
export type FinishKind = 'clay' | 'matte' | 'gloss' | 'metal' | 'brushed' | 'glass' | 'frosted' | 'glow';
export const FINISHES: FinishKind[] = ['clay', 'matte', 'gloss', 'metal', 'brushed', 'glass', 'frosted', 'glow'];

/** A new material for a finish in a colour. Dispose of it when done (the Finish component does). */
export const finish = (kind: FinishKind, color = '#D8D6D0'): THREE.Material => {
  const c = new THREE.Color(color);
  switch (kind) {
    case 'clay':
      return new THREE.MeshStandardMaterial({color: c, roughness: 0.92, metalness: 0});
    case 'matte':
      return new THREE.MeshStandardMaterial({color: c, roughness: 0.62, metalness: 0});
    case 'gloss':
      return new THREE.MeshPhysicalMaterial({color: c, roughness: 0.32, metalness: 0, clearcoat: 1, clearcoatRoughness: 0.06});
    case 'metal':
      return new THREE.MeshStandardMaterial({color: c, roughness: 0.18, metalness: 1});
    case 'brushed':
      return new THREE.MeshStandardMaterial({color: c, roughness: 0.42, metalness: 1});
    case 'glass':
      return new THREE.MeshPhysicalMaterial({color: c, roughness: 0.04, metalness: 0, transmission: 1, thickness: 0.6, ior: 1.45,
        attenuationColor: c, attenuationDistance: 2.5, specularIntensity: 1});
    case 'frosted':
      return new THREE.MeshPhysicalMaterial({color: c, roughness: 0.48, metalness: 0, transmission: 1, thickness: 0.8, ior: 1.4});
    case 'glow':
      return new THREE.MeshBasicMaterial({color: c, toneMapped: false});
  }
};

/** A finish as a mesh's material: <mesh><boxGeometry /><Finish kind="metal" color={colors.ink} /></mesh>. */
export const Finish: React.FC<{kind: FinishKind; color?: string}> = ({kind, color}) => {
  const material = useMemo(() => finish(kind, color), [kind, color]);
  useEffect(() => () => material.dispose(), [material]);
  return <primitive object={material} attach="material" />;
};
