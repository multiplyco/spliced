// A flat SVG (a logo, an icon, a mark) made solid: its filled shapes extruded to a depth, with a rounded edge.
//
//   const {logo, colors} = profileTokens('acme');
//   <Extruded src={logo!} size={3} finish="gloss" rotation-y={m.move(t, cue) * Math.PI * 2} />
//
// Only filled shapes count: outline the strokes in the SVG first (the profile's logo, cleaned by its digest, already is).
// Holes (the inside of an O) stay holes. Each shape keeps its own fill colour unless `color` is set.
// `depth` and `bevel` are fractions of the logo's width, so they read the same at any size.
import React, {useEffect, useMemo} from 'react';
import {useLoader, type ThreeElements} from '@react-three/fiber';
import {staticFile} from 'remotion';
import * as THREE from 'three';
import {SVGLoader} from 'three/addons/loaders/SVGLoader.js';
import {finish as makeFinish, type FinishKind} from './finish';

export type ExtrudedProps = Omit<ThreeElements['group'], 'children'> & {
  /** The SVG, as a path under remotion/public/ (a profile's logo is profileTokens('<profile>').logo). */
  src: string;
  /** Its width, in scene units (default 3). */
  size?: number;
  /** How deep it is, as a fraction of its width (default 0.08). */
  depth?: number;
  /** How round its edges are, as a fraction of its width (default 0.012; 0 for sharp). */
  bevel?: number;
  finish?: FinishKind;
  /** One colour for every shape; leave out to keep each shape's own fill. */
  color?: string;
  shadows?: boolean;
};

export const Extruded: React.FC<ExtrudedProps> = ({src, size = 3, depth = 0.08, bevel = 0.012, finish = 'gloss', color, shadows = true, ...group}) => {
  const svg = useLoader(SVGLoader, staticFile(src));

  const {parts, scale, centre} = useMemo(() => {
    const shapes: {shape: THREE.Shape; fill: THREE.Color}[] = [];
    for (const path of svg.paths) {
      const style = (path.userData?.style ?? {}) as {fill?: string};
      if (style.fill === 'none') continue;
      for (const shape of path.toShapes()) shapes.push({shape, fill: path.color});
    }
    if (!shapes.length) throw new Error(`${src} has no filled shapes to extrude (outline its strokes first)`);
    const box = new THREE.Box2();
    shapes.forEach(({shape}) => shape.getPoints().forEach((p) => box.expandByPoint(p)));
    const width = Math.max(box.max.x - box.min.x, box.max.y - box.min.y) || 1;
    const d = depth * width, b = bevel * width;
    const parts = shapes.map(({shape, fill}) => ({
      geometry: new THREE.ExtrudeGeometry(shape, {depth: d, bevelEnabled: b > 0, bevelThickness: b, bevelSize: b * 0.8, bevelSegments: 5, curveSegments: 24}),
      fill,
    }));
    const c = box.getCenter(new THREE.Vector2());
    return {parts, scale: size / width, centre: new THREE.Vector3(-c.x, -c.y, -d / 2)};
  }, [svg, src, size, depth, bevel]);
  useEffect(() => () => parts.forEach((p) => p.geometry.dispose()), [parts]);

  const materials = useMemo(() => parts.map((p) => makeFinish(finish, color ?? `#${p.fill.getHexString(THREE.SRGBColorSpace)}`)), [parts, finish, color]);
  useEffect(() => () => materials.forEach((m) => m.dispose()), [materials]);

  // SVG's y runs down the page; the stage's runs up, so the logo is flipped to read the right way round.
  return (
    <group {...group}>
      <group scale={[scale, -scale, scale]}>
        {parts.map((p, i) => (
          <mesh key={i} geometry={p.geometry} material={materials[i]} position={centre} castShadow={shadows} receiveShadow={shadows} />
        ))}
      </group>
    </group>
  );
};
