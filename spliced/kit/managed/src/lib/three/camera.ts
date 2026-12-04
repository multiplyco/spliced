// Camera moves for the 3D stage. A shot is where the camera is and what it looks at for a progress p (0 at the start of
// the move, 1 at its end). The progress comes from the film's motion profile, so a camera move eases like every other
// camera move in the film:
//
//   <Camera shot={shots.orbit({from: -30, to: 20})} p={m.camera(t, cue, 4)} />
//
// Never ease p by hand: m.camera (or m.move for an object-like move) is the curve, and `npm run check:motion` holds it.
// A turntable that never stops is p = (t - cue) / seconds: linear time, no curve.
import React, {useLayoutEffect} from 'react';
import {useThree} from '@react-three/fiber';
import * as THREE from 'three';

export type Vec3 = readonly [number, number, number];
/** Where the camera is, what it looks at, and (optionally) its lens as a vertical field of view in degrees. */
export type Framing = {position: Vec3; target: Vec3; fov?: number};
export type Shot = (p: number) => Framing;

const lerp = (a: number, b: number, k: number) => a + (b - a) * k;
const lerp3 = (a: Vec3, b: Vec3, k: number): Vec3 => [lerp(a[0], b[0], k), lerp(a[1], b[1], k), lerp(a[2], b[2], k)];
const DEG = Math.PI / 180;
const around = (target: Vec3, radius: number, height: number, angle: number): Vec3 =>
  [target[0] + Math.sin(angle * DEG) * radius, target[1] + height, target[2] + Math.cos(angle * DEG) * radius];

/** The shots the kit knows. Angles are degrees around the target (0 = in front, positive = to the viewer's right). */
export const shots = {
  /** The camera holds. */
  still: ({position = [0, 1, 8], target = [0, 0, 0], fov}: {position?: Vec3; target?: Vec3; fov?: number} = {}): Shot =>
    () => ({position, target, fov}),
  /** Round the object at one distance and height, from one angle to another. A turntable is from 0 to 360. */
  orbit: ({radius = 8, height = 1, from = -25, to = 25, target = [0, 0, 0], fov}: {radius?: number; height?: number; from?: number; to?: number; target?: Vec3; fov?: number} = {}): Shot =>
    (p) => ({position: around(target, radius, height, lerp(from, to, p)), target, fov}),
  /** Straight at the object, closing in (from and to are distances). */
  pushIn: ({from = 10, to = 6, angle = 0, height = 0.6, target = [0, 0, 0], fov}: {from?: number; to?: number; angle?: number; height?: number; target?: Vec3; fov?: number} = {}): Shot =>
    (p) => ({position: around(target, lerp(from, to, p), height, angle), target, fov}),
  /** Rising or sinking past the object, still looking at it (from and to are heights). */
  crane: ({radius = 8, from = -0.5, to = 3, angle = 0, target = [0, 0, 0], fov}: {radius?: number; from?: number; to?: number; angle?: number; target?: Vec3; fov?: number} = {}): Shot =>
    (p) => ({position: around(target, radius, lerp(from, to, p), angle), target, fov}),
  /** From one place to another in a straight line, looking at one point (or from one point to another). */
  dolly: ({from, to, target = [0, 0, 0], targetTo, fov}: {from: Vec3; to: Vec3; target?: Vec3; targetTo?: Vec3; fov?: number}): Shot =>
    (p) => ({position: lerp3(from, to, p), target: targetTo ? lerp3(target, targetTo, p) : target, fov}),
  /** The lens changes, the camera stays: a zoom (from and to are fields of view in degrees; smaller is closer). */
  zoom: ({position = [0, 1, 8], target = [0, 0, 0], from = 30, to = 18}: {position?: Vec3; target?: Vec3; from?: number; to?: number} = {}): Shot =>
    (p) => ({position, target, fov: lerp(from, to, p)}),
};

/** One shot handing over to another: k = 0 is all a, 1 is all b. Give k from the profile (m.camera) for a smooth handover. */
export const between = (a: Shot, b: Shot, k: number): Shot => (p) => {
  const A = a(p), B = b(p);
  const fov = A.fov !== undefined || B.fov !== undefined ? lerp(A.fov ?? B.fov!, B.fov ?? A.fov!, k) : undefined;
  return {position: lerp3(A.position, B.position, k), target: lerp3(A.target, B.target, k), fov};
};

/**
 * Where a point on the stage lands in the frame, in pixels from the top left: for words, callouts and lines drawn in 2D
 * that follow a 3D object. Give it the same framing the Camera has (shot(p)) and the Stage3D's fov (default 30).
 *   const f = shot(p); const [x, y] = onScreen(f, [0, 1.2, 0], width, height);
 */
export const onScreen = (framing: Framing, point: Vec3, width: number, height: number, fov = 30): [number, number] => {
  const cam = new THREE.PerspectiveCamera(framing.fov ?? fov, width / height, 0.1, 200);
  cam.position.set(...framing.position);
  cam.lookAt(...framing.target);
  cam.updateMatrixWorld();
  const v = new THREE.Vector3(...point).project(cam);
  return [((v.x + 1) / 2) * width, ((1 - v.y) / 2) * height];
};

/** Puts the stage's camera where the shot says for this progress. One per Stage3D. */
export const Camera: React.FC<{shot: Shot; p: number}> = ({shot, p}) => {
  const camera = useThree((s) => s.camera) as THREE.PerspectiveCamera;
  const f = shot(p);
  const [px, py, pz] = f.position, [tx, ty, tz] = f.target;
  useLayoutEffect(() => {
    camera.position.set(px, py, pz);
    if (f.fov !== undefined && camera.fov !== f.fov) {
      camera.fov = f.fov;
      camera.updateProjectionMatrix();
    }
    camera.lookAt(tx, ty, tz);
    camera.updateMatrixWorld();
  }, [camera, px, py, pz, tx, ty, tz, f.fov]);
  return null;
};
