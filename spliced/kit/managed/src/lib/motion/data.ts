// A motion profile as data, and how a role moves. The kit's own profiles are data (kit-profiles.json), and so is a
// project's own (profiles/<slug>/motion.json, which Spliced writes into src/profiles.generated.ts as GENERATED_MOTION).
// Spliced's HyperFrames films read the same data (Spliced's hfmotion.py) with the same formulas, so a profile moves on
// the same curves and springs whichever engine draws the film. The shape is in Spliced's docs (profiles.md, "Motion as data").
import {Easing} from 'remotion';
import {appleSpec} from './apple';
import {M3_EASING, M3_SPRING_TOKENS, m3Spring, type M3Easing, type M3Scheme, type M3SpringToken} from './material3';
import {KIT_CURVES, type Bezier, type CurveName, type MotionSpec, type Profile, type Role, type ViewChangeKind} from './spec';
import {clamp01, fromDamping, fromStiffness, springStep, type SpringSpec} from './spring';

/**
 * A spring, in whichever form it was tuned in:
 * - {duration, bounce}: Apple's (SwiftUI), damping ratio 1 - bounce;
 * - {stiffness, damping, mass?}: Remotion's spring config (and CSS-in-JS libraries'), mass 1 unless given;
 * - {stiffness, dampingRatio}: a Material 3 token as published (mass 1), not slowed for film;
 * - {m3, scheme?}: a Material 3 token by name, slowed for film as m3Spring does;
 * - {omega, zeta}: natural frequency (rad/s) and damping ratio, as the kit works internally.
 */
export type SpringData =
  | {duration: number; bounce?: number}
  | {stiffness: number; damping: number; mass?: number}
  | {stiffness: number; dampingRatio: number}
  | {m3: M3SpringToken; scheme?: M3Scheme}
  | {omega: number; zeta: number};

/** A role: a tween (a curve by name or four bezier values, and its seconds) or a spring. */
export type RoleData =
  | {curve: CurveName | Bezier | readonly number[]; seconds: number; source?: string}
  | {spring: SpringData; source?: string};

export type MotionData = {
  name: string;
  feel?: string;
  roles: Record<Role, RoleData>;
  stagger: number;
  viewChange: {kind: ViewChangeKind | string; seconds: number};
  idle: number;
  text?: {style: 'sharpen' | 'greyToInk' | string; grey?: string};
};

/** A spring in any of its forms as natural frequency and damping ratio. */
export const springFromData = (s: SpringData): SpringSpec => {
  if ('omega' in s) return {omega: s.omega, zeta: s.zeta};
  if ('m3' in s) return m3Spring(s.m3 in M3_SPRING_TOKENS.expressive ? s.m3 : 'defaultSpatial', s.scheme === 'standard' ? 'standard' : 'expressive');
  if ('duration' in s) return appleSpec({duration: s.duration, bounce: s.bounce ?? 0});
  if ('dampingRatio' in s) return fromStiffness(s.stiffness, s.dampingRatio);
  return fromDamping(s.stiffness, s.damping, s.mass ?? 1);
};

/** One role as the kit's MotionSpec. */
export const roleFromData = (r: RoleData): MotionSpec =>
  'spring' in r
    ? {kind: 'spring', spring: springFromData(r.spring), source: r.source ?? ''}
    : {kind: 'tween', curve: (Array.isArray(r.curve) ? (r.curve.slice(0, 4) as unknown as Bezier) : r.curve) as CurveName | Bezier, seconds: r.seconds, source: r.source ?? ''};

/** A whole motion profile from its data. */
export const profileFromData = (d: MotionData, name: string = d.name): Profile => {
  const roles = {} as Record<Role, MotionSpec>;
  for (const r of Object.keys(d.roles) as Role[]) roles[r] = roleFromData(d.roles[r]);
  const style = d.text?.style === 'greyToInk' ? 'greyToInk' : d.text ? 'sharpen' : undefined;
  return {
    name,
    feel: d.feel ?? '',
    roles,
    stagger: d.stagger,
    viewChange: {kind: d.viewChange.kind as ViewChangeKind, seconds: d.viewChange.seconds},
    idle: d.idle,
    ...(style ? {text: {style, ...(d.text?.grey ? {grey: d.text.grey} : {})}} : {}),
  };
};

const BEZIERS = new Map<string, (x: number) => number>();
/** A curve by name, or a cubic-bezier from its four values. */
export const curveOf = (c: CurveName | Bezier): ((x: number) => number) => {
  if (typeof c !== 'string') {
    const key = c.join(',');
    if (!BEZIERS.has(key)) BEZIERS.set(key, Easing.bezier(c[0], c[1], c[2], c[3]));
    return BEZIERS.get(key)!;
  }
  return c in KIT_CURVES ? KIT_CURVES[c as keyof typeof KIT_CURVES] : M3_EASING[c as M3Easing] ?? M3_EASING.standard;
};

/** Evaluate a spec: progress of a motion started at `start` (0 before it). */
export const evalSpec = (spec: MotionSpec, t: number, start: number, seconds?: number) =>
  spec.kind === 'spring' ? springStep(t - start, spec.spring) : curveOf(spec.curve)(clamp01((t - start) / (seconds ?? spec.seconds)));
