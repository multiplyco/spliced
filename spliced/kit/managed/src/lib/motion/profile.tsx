// Motion profiles: the semantic layer between film code and the motion systems.
//
// Film code asks for a ROLE (enter, exit, move, ui, emphasis, camera, textReveal, viewChange, idle),
// never a raw curve. A profile maps every role to a token from one system, so a film has one
// motion language and switching it is one line:
//
//   const m = motion('soft');
//   const k = m.enter(t, start);                 // 0..1 progress (springs may overshoot 1)
//   const words = m.textReveal(t, start, i);     // i-th word, staggered by the profile
//   <m.ViewChange t={t} start={cue} from={<A/>} to={<B/>} />
//   m.seconds('enter')                            // how long a role takes, for laying out cues
//
// The built-in profiles are data (kit-profiles.json, read by data.ts). Every Spliced profile of the project
// (profiles/<slug>/) comes as code too: Spliced writes their motion and tokens to src/profiles.generated.ts and they are
// derived here from their base (derive.ts), so motion('<profile>') and profileTokens('<profile>') need no hand-written
// code. A profile with a motion of its own (profiles/<slug>/motion.json, GENERATED_MOTION) is a base like the built-in
// ones, and Spliced's HyperFrames films read the same data. A project can still hand-write one in src/profiles.ts (its
// file, never replaced by `spliced kit update`); one there with a profile's name wins, unless that name has motion data.
// `npm run check:motion` flags hand-written easing in film code, so motion stays on the profile.
import React from 'react';
import {M3_EASING} from './material3';
import {type Profile, type ViewChangeKind, type Role} from './spec';
import {PROJECT_PROFILES} from '../../profiles';
import {GENERATED_PROFILES, GENERATED_MOTION} from '../../profiles.generated';
import {deriveProfile, type GeneratedProfile} from './derive';
import {evalSpec, profileFromData, type MotionData} from './data';
import KIT_DATA from './kit-profiles.json';
import {clamp01, settleTime} from './spring';
import {FadeThrough, SharedAxis} from './M3Transitions';

/**
 * The kit's own motion profiles, as data (kit-profiles.json), the same data Spliced's HyperFrames films move on:
 * - soft: calm and precise on a white stage: things arrive fast and land soft, the camera is slow, nothing bounces;
 * - material: Material 3's emphasized curves, expressive springs, shared-axis view changes;
 * - apple: Apple-style springs everywhere, a little bounce on UI, smooth camera;
 * - splice: Spliced, the app (Spliced's web/splice-tokens.css): the brand's own curves, film-slowed. Things arrive on
 *   ease-out (fast, then a long settle), UI on ease-ui, and anything that rises or sinks (the logo's blocks, the
 *   camera) on ease-sink. Words sharpen in. No bounce.
 */
export const BUILT_IN_PROFILES = Object.fromEntries(
  Object.entries(KIT_DATA as unknown as Record<string, MotionData>).map(([k, d]) => [k, profileFromData(d, k)]),
) as {[K in keyof typeof KIT_DATA]: Profile};
type Generated = typeof GENERATED_PROFILES;
const GENERATED_LIST = GENERATED_PROFILES as Record<string, GeneratedProfile>;
/** The project's own motion profiles as data (profiles/<slug>/motion.json): they win over an entry of the same name in
 * src/profiles.ts, so the data is the one source both engines read. */
const DATA_PROFILES = Object.fromEntries(
  Object.entries(GENERATED_MOTION as unknown as Record<string, MotionData>).map(([k, d]) => [k, profileFromData(d, k)]),
) as Record<string, Profile>;
const HAND_WRITTEN = Object.fromEntries(Object.entries(PROJECT_PROFILES as Record<string, Profile>).filter(([k]) => !(k in DATA_PROFILES))) as typeof PROJECT_PROFILES;
const BASES: Record<string, Profile> = {...BUILT_IN_PROFILES, ...HAND_WRITTEN, ...DATA_PROFILES};
/** The project's Spliced profiles (src/profiles.generated.ts), each derived from its base motion profile. */
const DERIVED = Object.fromEntries(
  Object.entries(GENERATED_LIST).map(([k, g]) => [k, deriveProfile(BASES[g.motion?.base] ?? BUILT_IN_PROFILES.soft, g.motion ?? {base: 'soft'}, k, g.about || g.name)]),
) as {[K in keyof Generated]: Profile};
/** Every profile a film can name: the built-in ones, the project's Spliced profiles, and its own (src/profiles.ts), which win on
 * a clash unless the name has motion data (a profile with its own motion.json moves on that data, as its Spliced profile says). */
export const PROFILES = {...BUILT_IN_PROFILES, ...DERIVED, ...HAND_WRITTEN};
/** A Spliced profile's tokens: its palette (and colors by name), headline and text fonts, and logo (a staticFile path). */
export const profileTokens = (name: keyof Generated): GeneratedProfile => GENERATED_LIST[name as string];
export type ProfileName = keyof typeof PROFILES;

const hex = (c: string) => [1, 3, 5].map((i) => parseInt(c.slice(i, i + 2), 16));
/** Mix two #rrggbb colours (k = 0 gives a, 1 gives b). */
export const mixHex = (a: string, b: string, k: number) => {
  const A = hex(a), B = hex(b), q = Math.max(0, Math.min(1, k));
  return '#' + A.map((v, i) => Math.round(v + (B[i] - v) * q).toString(16).padStart(2, '0')).join('');
};

const BlurThrough: React.FC<{t: number; start: number; seconds: number; from: React.ReactNode; to: React.ReactNode; style?: React.CSSProperties}> = ({t, start, seconds, from, to, style}) => {
  const p = clamp01((t - start) / seconds);
  const a = clamp01(p / 0.5), b = M3_EASING.emphasizedDecelerate(clamp01((p - 0.35) / 0.65));
  return (
    <div style={{position: 'relative', overflow: 'hidden', ...style}}>
      {a < 1 && <div style={{position: 'absolute', inset: 0, opacity: 1 - a, filter: `blur(${16 * a}px)`, transform: `translateY(${-12 * a}px)`}}>{from}</div>}
      {b > 0 && <div style={{position: 'absolute', inset: 0, opacity: b, filter: `blur(${16 * (1 - b)}px)`, transform: `translateY(${12 * (1 - b)}px)`}}>{to}</div>}
    </div>
  );
};

type ViewChangeProps = {t: number; start: number; from: React.ReactNode; to: React.ReactNode; back?: boolean; kind?: ViewChangeKind; style?: React.CSSProperties};
// One stable component per profile, so React doesn't remount the view change on every frame.
const VIEW_CHANGE = new Map<Profile, React.FC<ViewChangeProps>>();
const viewChangeFor = (p: Profile) => {
  if (!VIEW_CHANGE.has(p)) VIEW_CHANGE.set(p, makeViewChange(p));
  return VIEW_CHANGE.get(p)!;
};
const makeViewChange = (p: Profile) => {
  const ViewChange: React.FC<ViewChangeProps> = ({t, start, from, to, back, kind, style}) => {
    const k = kind ?? p.viewChange.kind, s = p.viewChange.seconds || 0.6;
    const ms = (s * 1000) / 2; // the M3 components stretch by FILM_STRETCH (2)
    if (k === 'cut') return <div style={{position: 'relative', overflow: 'hidden', ...style}}><div style={{position: 'absolute', inset: 0}}>{t < start ? from : to}</div></div>;
    if (k === 'fadeThrough') return <FadeThrough t={t} start={start} duration={ms} from={from} to={to} style={style} />;
    if (k === 'blurThrough') return <BlurThrough t={t} start={start} seconds={s} from={from} to={to} style={style} />;
    return <SharedAxis t={t} start={start} duration={ms} axis={k === 'sharedAxisX' ? 'x' : k === 'sharedAxisY' ? 'y' : 'z'} back={back} from={from} to={to} style={style} />;
  };
  ViewChange.displayName = `ViewChange(${p.name})`;
  return ViewChange;
};

/** The motion API for one film. */
export const motion = (name: ProfileName | Profile = 'soft') => {
  const p: Profile = typeof name === 'string' ? PROFILES[name] : name;
  const role = (r: Role) => (t: number, start: number, seconds?: number) => evalSpec(p.roles[r], t, start, seconds);
  return {
    profile: p,
    enter: role('enter'), exit: role('exit'), move: role('move'), ui: role('ui'), emphasis: role('emphasis'), camera: role('camera'),
    /** i-th item of a group (word, card, row), staggered by the profile. */
    textReveal: (t: number, start: number, i = 0) => evalSpec(p.roles.textReveal, t, start + i * p.stagger),
    /**
     * Style for the i-th word of a line, in the profile's text style. Spread it on a span:
     * <span style={m.word(t, cue, i, ink)}>{w}</span>. Keep unsaid words in the layout (opacity 0), so lines never shift.
     */
    word: (t: number, start: number, i = 0, ink = '#0B152B'): React.CSSProperties => {
      const k = evalSpec(p.roles.textReveal, t, start + i * p.stagger);
      if (p.text?.style === 'greyToInk') {
        const a = Math.min(1, k / 0.35), c = Math.max(0, (k - 0.3) / 0.7);
        return {display: 'inline-block', opacity: a, color: mixHex(p.text.grey ?? '#C9C9CE', ink, c), transform: `translateY(${6 * (1 - a)}px)`};
      }
      return {display: 'inline-block', opacity: Math.min(1, k), color: ink, filter: `blur(${10 * Math.max(0, 1 - k)}px)`, transform: `translateY(${18 * (1 - k)}px)`};
    },
    stagger: (i: number) => i * p.stagger,
    /** Seconds a role takes (tweens: their duration; springs: until settled within 0.1%). */
    seconds: (r: Role) => {
      const s = p.roles[r];
      return s.kind === 'tween' ? s.seconds : settleTime(s.spring);
    },
    /** Never-still float for holds, scaled by the profile (0 = off). */
    idle: (t: number, k: number) => ({
      x: (Math.sin(t * 0.63 + k * 2.1) * 1.2 + Math.sin(t * 1.07 + k) * 0.6) * p.idle,
      y: (Math.sin(t * 0.91 + k * 1.3) * 2.4 + Math.sin(t * 0.47 + k * 0.7) * 1.2) * p.idle,
    }),
    ViewChange: viewChangeFor(p),
  };
};
export type Motion = ReturnType<typeof motion>;
