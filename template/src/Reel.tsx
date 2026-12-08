// Claude Wrapped video. 1080x1920, 30 fps. All words and numbers come from data.ts (written by scripts/build.py).
// Layout keeps text between y=260 and y=1500 so Instagram/TikTok Stories UI never covers it.
import '@fontsource-variable/bricolage-grotesque/wdth.css';
import '@fontsource/jetbrains-mono/400.css';
import '@fontsource/jetbrains-mono/700.css';
import '@fontsource-variable/roboto-flex/wdth.css';
import '@fontsource-variable/noto-sans-sc';
import React, {useEffect, useState} from 'react';
import {AbsoluteFill, Easing, Img, continueRender, delayRender, interpolate, spring, staticFile, useCurrentFrame} from 'remotion';
import {BEAT, DATA, TIMELINE} from './data';

const FPS = 30;
const BAR = BEAT * 4;
// palette from the chosen theme (THEMES in scripts/build.py); every theme fills the same roles
const C = DATA.theme as {cream: string; ink: string; violet: string; pink: string; sun: string; lime: string; orange: string; forest: string; night: string; sky: string; mint: string; claude: string; shapes: string};
/** blend two #rrggbb colors: k=0 gives a, k=1 gives b */
const mix = (a: string, b: string, k: number) => {
  const h = (c: string, i: number) => parseInt(c.slice(1 + i * 2, 3 + i * 2), 16);
  return '#' + [0, 1, 2].map((i) => Math.round(h(a, i) * (1 - k) + h(b, i) * k).toString(16).padStart(2, '0')).join('');
};
// Bricolage for Latin scripts; Roboto Flex (has a width axis too) where Bricolage lacks letters (Cyrillic, Azerbaijani ə);
// Noto Sans SC picks up Chinese characters.
const DISPLAY = DATA.font === 'flex' ? '"Roboto Flex Variable", "Noto Sans SC Variable", sans-serif' : '"Bricolage Grotesque Variable", "Noto Sans SC Variable", sans-serif';
const MONO = '"JetBrains Mono", "Noto Sans SC Variable", monospace';
const T = DATA.t;
// Claude symbol (Simple Icons, CC0 path data). Claude is a trademark of Anthropic; shown unaltered to say what the video is about.
const CLAUDE_PATH = 'm4.7144 15.9555 4.7174-2.6471.079-.2307-.079-.1275h-.2307l-.7893-.0486-2.6956-.0729-2.3375-.0971-2.2646-.1214-.5707-.1215-.5343-.7042.0546-.3522.4797-.3218.686.0608 1.5179.1032 2.2767.1578 1.6514.0972 2.4468.255h.3886l.0546-.1579-.1336-.0971-.1032-.0972L6.973 9.8356l-2.55-1.6879-1.3356-.9714-.7225-.4918-.3643-.4614-.1578-1.0078.6557-.7225.8803.0607.2246.0607.8925.686 1.9064 1.4754 2.4893 1.8336.3643.3035.1457-.1032.0182-.0728-.164-.2733-1.3539-2.4467-1.445-2.4893-.6435-1.032-.17-.6194c-.0607-.255-.1032-.4674-.1032-.7285L6.287.1335 6.6997 0l.9957.1336.419.3642.6192 1.4147 1.0018 2.2282 1.5543 3.0296.4553.8985.2429.8318.091.255h.1579v-.1457l.1275-1.706.2368-2.0947.2307-2.6957.0789-.7589.3764-.9107.7468-.4918.5828.2793.4797.686-.0668.4433-.2853 1.8517-.5586 2.9021-.3643 1.9429h.2125l.2429-.2429.9835-1.3053 1.6514-2.0643.7286-.8196.85-.9046.5464-.4311h1.0321l.759 1.1293-.34 1.1657-1.0625 1.3478-.8804 1.1414-1.2628 1.7-.7893 1.36.0729.1093.1882-.0183 2.8535-.607 1.5421-.2794 1.8396-.3157.8318.3886.091.3946-.3278.8075-1.967.4857-2.3072.4614-3.4364.8136-.0425.0304.0486.0607 1.5482.1457.6618.0364h1.621l3.0175.2247.7892.522.4736.6376-.079.4857-1.2142.6193-1.6393-.3886-3.825-.9107-1.3113-.3279h-.1822v.1093l1.0929 1.0686 2.0035 1.8092 2.5075 2.3314.1275.5768-.3218.4554-.34-.0486-2.2039-1.6575-.85-.7468-1.9246-1.621h-.1275v.17l.4432.6496 2.3436 3.5214.1214 1.0807-.17.3521-.6071.2125-.6679-.1214-1.3721-1.9246L14.38 17.959l-1.1414-1.9428-.1397.079-.674 7.2552-.3156.3703-.7286.2793-.6071-.4614-.3218-.7468.3218-1.4753.3886-1.9246.3157-1.53.2853-1.9004.17-.6314-.0121-.0425-.1397.0182-1.4328 1.9672-2.1796 2.9446-1.7243 1.8456-.4128.164-.7164-.3704.0667-.6618.4008-.5889 2.386-3.0357 1.4389-1.882.929-1.0868-.0062-.1579h-.0546l-6.3385 4.1164-1.1293.1457-.4857-.4554.0608-.7467.2307-.2429 1.9064-1.3114Z';

/* ---------------- helpers ---------------- */
const clamp = {extrapolateLeft: 'clamp' as const, extrapolateRight: 'clamp' as const};
const ip = (t: number, a: number[], b: number[], easing?: (n: number) => number) => interpolate(t, a, b, {...clamp, easing});
const EASE = {
  smooth: Easing.inOut(Easing.cubic),
  snap: Easing.bezier(0.75, 0, 0.12, 1),
  out: Easing.out(Easing.cubic),
  back: Easing.out(Easing.back(1.7)),
};
const snap = EASE.snap;
const sp = (d: number, damping = 13, stiffness = 180) => (d <= 0 ? 0 : spring({frame: Math.round(d * FPS), fps: FPS, config: {damping, stiffness, mass: 0.7}}));
const rnd = (i: number, k = 1) => {
  const x = Math.sin(i * 127.1 + k * 311.7) * 43758.5453;
  return x - Math.floor(x);
};
const bt = (bars: number, beats = 0) => bars * BAR + beats * BEAT;

/** width of display text at a size */
const textW = (text: string, size: number) => {
  const c = document.createElement('canvas').getContext('2d')!;
  c.font = `800 ${size}px ${DISPLAY}`;
  (c as unknown as {fontStretch: string}).fontStretch = 'condensed';
  return c.measureText(text).width;
};

/** largest font size (<= max) at which the text fits maxW, for the condensed display face */
const fitSize = (text: string, maxW: number, max: number, stretch = 75, weight = 800) => {
  const c = document.createElement('canvas').getContext('2d')!;
  c.font = `${weight} 100px ${DISPLAY}`;
  (c as unknown as {fontStretch: string}).fontStretch = stretch <= 80 ? 'condensed' : stretch <= 90 ? 'semi-condensed' : 'normal';
  const w = c.measureText(text).width;
  return Math.min(max, Math.floor((maxW / Math.max(1, w)) * 100 * 0.97));
};

const useMyFonts = () => {
  const [ok, setOk] = useState(false);
  const [h] = useState(() => delayRender('fonts'));
  useEffect(() => {
    const text = JSON.stringify(DATA) + 'Aa0123456789';
    const fams = DISPLAY.split(',').slice(0, 2).concat(MONO.split(',').slice(0, 1)).map((f) => f.trim());
    Promise.all(fams.flatMap((f) => ['400', '600', '700', '800'].map((w) => document.fonts.load(`${w} 100px ${f}`, text)))).then(() => document.fonts.ready).then(() => {
      setOk(true);
      continueRender(h);
    });
  }, [h]);
  return ok;
};

/* ---------------- type ---------------- */

/** condensed display lines; each word rises out of a mask. hi = {wordIndex: color}. Shrinks to fit maxW. */
const Display: React.FC<{d: number; lines: string[]; x?: number; y: number; size: number; color: string; stagger?: number; align?: 'left' | 'center'; lh?: number; stretch?: number; hi?: Record<number, string>; maxW?: number}> = ({d, lines, x = 64, y, size, color, stagger = 0.07, align = 'left', lh = 0.92, stretch = 75, hi = {}, maxW}) => {
  const fs = Math.min(...lines.map((l) => fitSize(l, maxW ?? (align === 'center' ? 952 : 1016 - x), size, stretch)));
  let k = 0;
  return (
    <div style={{position: 'absolute', left: align === 'center' ? 0 : x, right: align === 'center' ? 0 : undefined, top: y, textAlign: align, fontFamily: DISPLAY, fontWeight: 800, fontStretch: `${stretch}%`, fontSize: fs, lineHeight: lh, letterSpacing: '-0.025em', color, whiteSpace: 'nowrap'}}>
      {lines.map((line, i) => {
        const words = line.split(' ');
        return (
          <div key={i} style={{overflow: 'hidden', paddingBottom: '0.08em', marginBottom: '-0.08em'}}>
            {words.map((w, j) => {
              const idx = k++;
              const p = snap(ip(d - idx * stagger, [0, 0.42], [0, 1]));
              return (
                <span key={j} style={{display: 'inline-block', whiteSpace: 'pre', color: hi[idx], transform: `translateY(${(1 - p) * 110}%) rotate(${(1 - p) * 6}deg)`, transformOrigin: 'left bottom'}}>
                  {w}{j < words.length - 1 ? ' ' : ''}
                </span>
              );
            })}
          </div>
        );
      })}
    </div>
  );
};

const Label: React.FC<{d: number; text: string; x?: number; y: number; color: string; size?: number}> = ({d, text, x = 64, y, color, size = 30}) => {
  if (d < 0) return null;
  const n = Math.max(0, Math.min(text.length, Math.floor(d / 0.025)));
  return (
    <div style={{position: 'absolute', left: x, top: y, fontFamily: MONO, fontWeight: 700, fontSize: size, letterSpacing: '0.14em', color, textTransform: 'uppercase', whiteSpace: 'pre'}}>
      {text.slice(0, n)}<span style={{opacity: n < text.length ? 1 : 0}}>_</span>
    </div>
  );
};

const Body: React.FC<{d: number; lines: string[]; x?: number; y: number; size?: number; color: string; weight?: number; align?: 'left' | 'center'; right?: number}> = ({d, lines, x = 64, y, size = 46, color, weight = 600, align = 'left', right = 64}) => (
  <div style={{position: 'absolute', left: align === 'center' ? 0 : x, right: align === 'center' ? 0 : right, top: y, textAlign: align, fontFamily: DISPLAY, fontWeight: weight, fontStretch: '100%', fontSize: size, lineHeight: 1.18, letterSpacing: '-0.01em', color}}>
    {lines.map((l, i) => {
      const p = EASE.out(ip(d - i * 0.12, [0, 0.4], [0, 1]));
      return <div key={i} style={{opacity: p, transform: `translateY(${(1 - p) * 30}px)`}}>{l}</div>;
    })}
  </div>
);

/** slot-machine number: each digit column rolls into place */
const Odometer: React.FC<{d: number; value: string; x?: number; y: number; size: number; color: string; align?: 'left' | 'center'; maxW?: number}> = ({d, value, x = 64, y, size, color, align = 'left', maxW}) => {
  if (d < 0) return null;
  const fs = fitSize(value, maxW ?? 952, size);
  const chars = Array.from(value);
  const h = Math.round(fs * 0.95);
  return (
    <div style={{position: 'absolute', left: align === 'center' ? 0 : x, right: align === 'center' ? 0 : undefined, top: y, display: 'flex', justifyContent: align === 'center' ? 'center' : 'flex-start', fontFamily: DISPLAY, fontWeight: 800, fontStretch: '75%', fontSize: fs, lineHeight: `${h}px`, letterSpacing: '-0.03em', color, fontVariantNumeric: 'tabular-nums'}}>
      {chars.map((c, i) => {
        const delay = (chars.length - 1 - i) * 0.08;
        if (!/[0-9]/.test(c)) {
          const q = snap(ip(d - delay, [0, 0.3], [0, 1]));
          return <span key={i} style={{display: 'inline-block', height: h, overflow: 'hidden', whiteSpace: 'pre'}}><span style={{display: 'inline-block', transform: `translateY(${(1 - q) * 100}%)`}}>{c}</span></span>;
        }
        const target = Number(c) + 10 * (2 + (i % 2));
        const pos = target * ip(d - delay, [0, 0.95], [0, 1], EASE.out);
        return (
          <span key={i} style={{display: 'inline-block', height: h, overflow: 'hidden'}}>
            <span style={{display: 'block', transform: `translateY(${-pos * h}px)`}}>
              {Array.from({length: target + 2}, (_, j) => <span key={j} style={{display: 'block', height: h}}>{j % 10}</span>)}
            </span>
          </span>
        );
      })}
    </div>
  );
};

/* ---------------- graphics ---------------- */

const ClaudeMark: React.FC<{size: number; color: string; x: number; y: number; rot?: number; scale?: number}> = ({size, color, x, y, rot = 0, scale = 1}) => (
  <svg width={size} height={size} viewBox="0 0 24 24" style={{position: 'absolute', left: x, top: y, transform: `rotate(${rot}deg) scale(${scale})`}}>
    <path d={CLAUDE_PATH} fill={color} />
  </svg>
);

const Header: React.FC<{d: number; color: string; mark?: string}> = ({d, color, mark = C.claude}) => (
  <>
    <ClaudeMark size={42} color={mark} x={60} y={262} rot={d * 40} scale={sp(d, 12, 200)} />
    <Label d={d - 0.05} text="Claude Wrapped" x={116} y={269} color={color} size={26} />
  </>
);

const Star: React.FC<{d: number; x: number; y: number; r: number; color: string; n?: number; inner?: number; spin?: number; children?: React.ReactNode}> = ({d, x, y, r, color, n = 12, inner = 0.55, spin = 25, children}) => {
  if (d < 0) return null;
  const s = sp(d, 9, 180);
  const pts = Array.from({length: n * 2}, (_, i) => {
    const a = (i / (n * 2)) * Math.PI * 2 - Math.PI / 2;
    const rr = i % 2 ? r * inner : r;
    return `${(r + Math.cos(a) * rr).toFixed(1)},${(r + Math.sin(a) * rr).toFixed(1)}`;
  }).join(' ');
  return (
    <div style={{position: 'absolute', left: x - r, top: y - r, width: 2 * r, height: 2 * r, transform: `scale(${s})`}}>
      <svg width={2 * r} height={2 * r} style={{position: 'absolute', inset: 0, transform: `rotate(${d * spin}deg)`}}><polygon points={pts} fill={color} /></svg>
      <div style={{position: 'absolute', inset: 0, display: 'flex', alignItems: 'center', justifyContent: 'center'}}>{children}</div>
    </div>
  );
};

const Flower: React.FC<{d: number; x: number; y: number; r: number; color: string; lobes?: number; spin?: number}> = ({d, x, y, r, color, lobes = 7, spin = 18}) => {
  if (d < 0) return null;
  const s = sp(d, 10, 170);
  const pts = Array.from({length: 140}, (_, i) => {
    const a = (i / 140) * Math.PI * 2;
    const rr = r * (0.78 + 0.22 * Math.cos(lobes * a));
    return `${(r + Math.cos(a) * rr).toFixed(1)},${(r + Math.sin(a) * rr).toFixed(1)}`;
  }).join(' ');
  return <svg width={2 * r} height={2 * r} style={{position: 'absolute', left: x - r, top: y - r, transform: `scale(${s}) rotate(${d * spin}deg)`}}><polygon points={pts} fill={color} /></svg>;
};

const Circle: React.FC<{d: number; x: number; y: number; r: number; color: string; beat?: boolean}> = ({d, x, y, r, color, beat}) => {
  const s = EASE.back(ip(d, [0, 0.5], [0, 1]));
  const k = beat && d > 0 ? 1 + 0.03 * Math.exp(-((d % BEAT) * 10)) : 1;
  return <div style={{position: 'absolute', left: x - r, top: y - r, width: 2 * r, height: 2 * r, borderRadius: '50%', background: color, transform: `scale(${s * k})`}} />;
};

const RingText: React.FC<{d: number; x: number; y: number; r: number; text: string; color: string; size?: number}> = ({d, x, y, r, text, color, size = 34}) => {
  if (d < 0) return null;
  return (
    <svg width={2 * r + 120} height={2 * r + 120} style={{position: 'absolute', left: x - r - 60, top: y - r - 60, opacity: ip(d, [0, 0.4], [0, 1]), transform: `rotate(${d * 22}deg)`}}>
      <defs><path id={`ring${r}`} d={`M ${r + 60},${r + 60} m -${r},0 a ${r},${r} 0 1,1 ${2 * r},0 a ${r},${r} 0 1,1 -${2 * r},0`} /></defs>
      <text fontFamily={MONO} fontWeight={700} fontSize={size} letterSpacing={size * 0.2} fill={color}><textPath href={`#ring${r}`}>{text}</textPath></text>
    </svg>
  );
};

/** spinning Claude symbol: Blender clay render when available, else an extruded 2D version */
const Spark3D: React.FC<{t: number; x: number; y: number; size: number; d?: number; speed?: number}> = ({t, x, y, size, d = 1, speed = 1}) => {
  if (d < 0) return null;
  const s = EASE.back(ip(d, [0, 0.55], [0, 1]));
  if (DATA.has3d) {
    const i = (Math.floor(t * FPS * speed) % 120) + 1;
    return <Img src={staticFile(`spark/f_${String(i).padStart(4, '0')}.${DATA.ext3d}`)} style={{position: 'absolute', left: x - size / 2, top: y - size / 2, width: size, height: size, transform: `scale(${s})`}} />;
  }
  const a = 55 * Math.sin(t * speed * 1.3); // swing, never edge-on
  const layers = 10;
  return (
    <div style={{position: 'absolute', left: x - size / 2, top: y - size / 2, width: size, height: size, perspective: 1400, transform: `scale(${s})`}}>
      <div style={{position: 'absolute', inset: 0, transformStyle: 'preserve-3d', transform: `rotateY(${a}deg) rotateX(${8 * Math.sin(t)}deg)`}}>
        {Array.from({length: layers}, (_, i) => (
          <svg key={i} width={size * 0.8} height={size * 0.8} viewBox="0 0 24 24" style={{position: 'absolute', left: size * 0.1, top: size * 0.1, transform: `translateZ(${(i - layers / 2) * 2.2}px)`}}>
            <path d={CLAUDE_PATH} fill={i === layers - 1 || i === 0 ? '#E07A55' : '#A9472A'} />
          </svg>
        ))}
      </div>
    </div>
  );
};

/** floating clay shapes (Blender) — nothing when 3D frames were not rendered */
const Shapes3D: React.FC<{t: number; d: number; flip?: boolean; opacity?: number}> = ({t, d, flip, opacity = 1}) => {
  if (d < 0 || !DATA.has3d) return null;
  const i = (Math.floor(t * FPS) % 120) + 1;
  const s = ip(d, [0, 0.5], [0.6, 1], EASE.back);
  return <Img src={staticFile(`shapes/f_${String(i).padStart(4, '0')}.${DATA.ext3d}`)} style={{position: 'absolute', left: 0, top: 0, width: 1080, height: 1920, opacity: opacity * ip(d, [0, 0.2], [0, 1]), transform: `scale(${flip ? -s : s}, ${s})`, filter: C.shapes}} />;
};

const Grain: React.FC<{t: number}> = ({t}) => (
  <svg width={1080} height={1920} style={{position: 'absolute', inset: 0, mixBlendMode: 'multiply', opacity: 0.2, pointerEvents: 'none'}}>
    <filter id="grain"><feTurbulence type="fractalNoise" baseFrequency="0.85" numOctaves={2} seed={Math.floor(t * 12) % 50} /><feColorMatrix values="0 0 0 0 0.55  0 0 0 0 0.5  0 0 0 0 0.45  0 0 0 1.1 0" /></filter>
    <rect width={1080} height={1920} filter="url(#grain)" />
  </svg>
);

const Glow: React.FC<{d: number; colors: string[]}> = ({d, colors}) => (
  <AbsoluteFill style={{background: `radial-gradient(ellipse 75% 45% at ${70 + 8 * Math.sin(d * 1.2)}% ${80 + 4 * Math.cos(d)}%, ${colors[0]} 0%, ${colors[1]} 38%, transparent 75%)`, opacity: ip(d, [0, 0.6], [0, 1])}} />
);

const Bars: React.FC<{d: number; items: [string, number][]; base: number; hMax: number; delay: number; step: number; hiColor: string; color: string; labelColor: string; fmt: (v: number) => string; small?: boolean}> = ({d, items, base, hMax, delay, step, hiColor, color, labelColor, fmt, small}) => {
  const max = Math.max(...items.map((m) => m[1]), 1e-6);
  const gap = small ? 16 : 28;
  const bw = Math.min(160, (952 - gap * (items.length - 1)) / items.length);
  return (
    <>
      {items.map(([m, v], i) => {
        const top = v === max;
        const g = snap(ip(d - delay - i * step, [0, 0.55], [0, 1]));
        const bump = top && d > 1 ? 1 + 0.04 * Math.exp(-((d % BEAT) * 10)) : 1;
        const h = (v / max) * hMax * g * bump;
        const x = 64 + i * (bw + gap);
        return (
          <React.Fragment key={m + i}>
            <div style={{position: 'absolute', left: x, top: base - h, width: bw, height: h, borderRadius: Math.min(26, bw / 3), background: top ? hiColor : color}} />
            <div style={{position: 'absolute', left: x - 10, width: bw + 20, top: base - h - (small ? 44 : 58), textAlign: 'center', fontFamily: MONO, fontWeight: 700, fontSize: small ? 28 : 36, color: top && small ? hiColor : labelColor, opacity: g}}>{fmt(v)}</div>
            <div style={{position: 'absolute', left: x - 10, width: bw + 20, top: base + 16, textAlign: 'center', fontFamily: MONO, fontWeight: 700, fontSize: small ? 24 : 32, letterSpacing: '0.08em', color: labelColor}}>{m}</div>
          </React.Fragment>
        );
      })}
    </>
  );
};

/* ---------------- slides ---------------- */
type P = {d: number; t: number};

const Intro: React.FC<P> = ({d, t}) => (
  <AbsoluteFill style={{background: C.cream}}>
    <Circle d={d - 0.1} x={1010} y={430} r={250} color={C.violet} beat />
    <Flower d={d - bt(0, 2)} x={110} y={1800} r={230} color={C.orange} lobes={5} />
    <Label d={d - bt(0, 1)} text={T.introLabel} y={340} color={C.ink} />
    <Display d={d - bt(0, 1.5)} lines={T.introTitle} y={395} size={205} color={C.ink} stagger={0.16} maxW={760} />
    <RingText d={d - bt(1, 2)} x={700} y={1120} r={240} text={DATA.ringText} color={C.orange} />
    <Spark3D t={t} d={d - bt(1)} x={700} y={1120} size={520} speed={0.7} />
    <Body d={d - bt(2)} lines={T.introBody} y={1415} size={40} color={C.ink} />
  </AbsoluteFill>
);

const Since: React.FC<P> = ({d}) => (
  <AbsoluteFill style={{background: C.violet}}>
    <Circle d={d} x={540} y={1060} r={ip(d, [0, 1.9], [300, 420])} color={C.sun} />
    <Header d={d} color={C.cream} mark={C.sun} />
    <Label d={d - 0.1} text={T.sinceLabel} y={360} color={C.cream} />
    <Display d={d - 0.2} lines={T.sinceTitle} y={420} size={130} color={C.cream} />
    <Display d={d - BEAT * 1.5} lines={[DATA.sinceLabel]} y={880} size={320} color={C.ink} align="center" maxW={800} />
    <Body d={d - BEAT * 2.5} lines={[DATA.sinceLine]} y={1300} size={42} color={C.ink} align="center" />
  </AbsoluteFill>
);

const Heat: React.FC<P> = ({d}) => {
  const active = new Set<string>(DATA.activeDates);
  const months = DATA.heatMonths;
  const cols = months.length > 9 ? 4 : 3;
  const rows = Math.ceil(months.length / cols);
  const avail = 1340 - 820;
  const cell = Math.max(10, Math.min(34, Math.floor((avail / rows - 54) / 6 / 1.18), Math.floor((952 - (cols - 1) * 40) / cols / 7 / 1.18)));
  const gap = Math.max(3, Math.round(cell * 0.18));
  const blockW = 7 * (cell + gap);
  const blockH = 6 * (cell + gap) + 54;
  const colGap = cols > 1 ? Math.floor((952 - cols * blockW) / (cols - 1)) : 0;
  let idx = 0;
  return (
    <AbsoluteFill style={{background: C.lime}}>
      <Header d={d} color={C.ink} mark={C.ink} />
      <Label d={d - 0.1} text={T.heatLabel} y={360} color={C.ink} />
      <Display d={d - 0.2} lines={T.heatTitle} y={420} size={120} color={C.ink} />
      <Odometer d={d - BEAT * 2} value={DATA.days} y={636} size={150} color={C.violet} maxW={300} />
      <Display d={d - BEAT * 2.5} lines={[T.heatWord]} x={64 + Math.round(textW(DATA.days, fitSize(DATA.days, 300, 150)) * 0.97) + 28} y={640} size={120} color={C.ink} />
      {months.map((mo, mi) => {
        const off = (new Date(Date.UTC(DATA.year, mo.m, 1)).getUTCDay() + 6) % 7;
        const bx = 64 + (mi % cols) * (blockW + colGap);
        const by = 820 + Math.floor(mi / cols) * blockH + 44;
        const nDays = new Date(Date.UTC(DATA.year, mo.m + 1, 0)).getUTCDate();
        return (
          <React.Fragment key={mo.name}>
            <div style={{position: 'absolute', left: bx, top: by - 42, fontFamily: MONO, fontWeight: 700, fontSize: 26, letterSpacing: '0.12em', color: C.ink, opacity: ip(d - 0.6 - mi * 0.08, [0, 0.2], [0, 1])}}>{mo.name}</div>
            {Array.from({length: nDays}, (_, k) => {
              const day = k + 1;
              const iso = `${DATA.year}-${String(mo.m + 1).padStart(2, '0')}-${String(day).padStart(2, '0')}`;
              const inRange = day >= mo.from && day <= mo.to;
              const on = active.has(iso);
              const streak = iso >= DATA.streakFrom && iso <= DATA.streakTo;
              const at = 0.7 + (inRange ? idx++ : idx) * Math.min(0.016, 1.6 / 366);
              const p = sp(d - at, 11, 260);
              const glowOn = streak && on && d > bt(2);
              const col = !inRange ? 'rgba(22,20,18,.06)' : on ? (glowOn ? C.violet : C.ink) : 'rgba(22,20,18,.16)';
              const c = (k + off) % 7, r = Math.floor((k + off) / 7);
              const pulse = glowOn ? 1 + 0.15 * Math.exp(-(((d - bt(2)) % BEAT) * 9)) : 1;
              return <div key={iso} style={{position: 'absolute', left: bx + c * (cell + gap), top: by + r * (cell + gap), width: cell, height: cell, borderRadius: cell / 4, background: col, transform: `scale(${p * pulse})`}} />;
            })}
          </React.Fragment>
        );
      })}
      <Body d={d - bt(2)} lines={DATA.streakLines} y={1380} size={44} color={C.ink} />
    </AbsoluteFill>
  );
};

const Ask: React.FC<P> = ({d}) => (
  <AbsoluteFill style={{background: C.ink}}>
    {[0, 1, 2, 3].map((i) => {
      if (d < i * BEAT) return null;
      const k = ip(d - i * BEAT, [0, 1.4], [0, 1], EASE.out);
      return <div key={i} style={{position: 'absolute', left: 540 - 900 * k, top: 960 - 900 * k, width: 1800 * k, height: 1800 * k, borderRadius: '50%', border: `${10 * (1 - k) + 2}px solid ${C.pink}`, opacity: 1 - k}} />;
    })}
    <Header d={d} color={C.cream} />
    {T.ask.map((w: string, i: number) => (
      <Display key={i} d={d - (i ? BEAT * i : 0.05)} lines={[w]} y={600 + i * 180} size={190} color={i < 2 ? C.cream : C.pink} align="center" />
    ))}
  </AbsoluteFill>
);

const Hours: React.FC<P> = ({d, t}) => (
  <AbsoluteFill style={{background: C.pink}}>
    <Circle d={d} x={700} y={1040} r={520} color={mix(C.pink, '#FFFFFF', 0.25)} beat />
    <Shapes3D t={t} d={d - 0.2} />
    <Star d={d - BEAT} x={900} y={500} r={100} color={C.ink} n={10} inner={0.45} />
    <Header d={d} color={C.ink} mark={C.ink} />
    <Label d={d - 0.1} text={T.hoursLabel} y={360} color={C.ink} />
    <Display d={d - 0.2} lines={[T.hoursPre]} y={560} size={120} color={C.ink} maxW={740} />
    <Odometer d={d - 0.35} value={DATA.hours} y={690} size={400} color={C.ink} />
    <Display d={d - BEAT * 3} lines={[T.hoursPost]} y={1080} size={120} color={C.ink} />
    <Body d={d - bt(1)} lines={DATA.hoursLines} y={1300} size={46} color={C.ink} />
  </AbsoluteFill>
);

const Months: React.FC<P> = ({d}) => (
  <AbsoluteFill style={{background: C.orange}}>
    <Flower d={d - 0.2} x={980} y={440} r={170} color={C.sun} lobes={6} />
    <Header d={d} color={C.ink} mark={C.cream} />
    <Label d={d - 0.1} text={T.monthsLabel} y={360} color={C.ink} />
    <Display d={d - 0.2} lines={[DATA.topMonthFull]} y={410} size={260} color={C.cream} maxW={860} />
    <Bars d={d} items={DATA.monthHours} base={1300} hMax={520} delay={0.5} step={BEAT * 0.5 * Math.min(1, 5 / DATA.monthHours.length)} hiColor={C.lime} color={C.ink} labelColor={C.ink} fmt={(v) => v.toFixed(1).replace('.', DATA.dec)} small={DATA.monthHours.length > 6} />
    <Body d={d - bt(1)} lines={[DATA.topMonthLine]} y={1410} size={42} color={C.ink} />
  </AbsoluteFill>
);

const Clock: React.FC<P> = ({d}) => {
  const cx = 540, cy = 970, r0 = 115, rMax = 190;
  const hourly = DATA.hourly;
  const max = Math.max(...hourly, 1);
  const peak = hourly.indexOf(max);
  const hand = ip(d, [0.3, 1.8], [0, ((peak + 0.5) / 24) * 360 + 360], EASE.smooth);
  return (
    <AbsoluteFill style={{background: C.night}}>
      <Glow d={d} colors={[C.orange, C.pink + '55']} />
      <Header d={d} color={C.cream} />
      <Label d={d - 0.1} text={T.clockLabel} y={360} color={C.cream} />
      <Odometer d={d - 0.2} value={DATA.peakHour} y={410} size={250} color={C.lime} />
      <svg width={1080} height={1920} style={{position: 'absolute', inset: 0}}>
        {hourly.map((v, h) => {
          const a = ((h + 0.5) / 24) * Math.PI * 2 - Math.PI / 2;
          const g = EASE.out(ip(d - 0.3 - h * 0.03, [0, 0.6], [0, 1]));
          const len = 10 + (v / max) * rMax * g;
          const hot = h === peak && d > 1.8;
          const col = h >= 20 || h <= 2 ? C.pink : C.sky;
          return <line key={h} x1={cx + Math.cos(a) * r0} y1={cy + Math.sin(a) * r0} x2={cx + Math.cos(a) * (r0 + len)} y2={cy + Math.sin(a) * (r0 + len)} stroke={hot ? C.lime : col} strokeWidth={hot ? 30 : 24} strokeLinecap="round" />;
        })}
        <circle cx={cx} cy={cy} r={r0 - 16} fill="none" stroke="rgba(243,238,227,.25)" strokeWidth={3} />
        <line x1={cx} y1={cy} x2={cx + Math.sin((hand * Math.PI) / 180) * (r0 - 30)} y2={cy - Math.cos((hand * Math.PI) / 180) * (r0 - 30)} stroke={C.cream} strokeWidth={10} strokeLinecap="round" />
        <circle cx={cx} cy={cy} r={12} fill={C.cream} />
        {['00', '06', '12', '18'].map((l, i) => {
          const a = (i / 4) * Math.PI * 2 - Math.PI / 2;
          return <text key={l} x={cx + Math.cos(a) * (r0 + rMax + 36)} y={cy + Math.sin(a) * (r0 + rMax + 36) + 12} textAnchor="middle" fontFamily={MONO} fontWeight={700} fontSize={30} fill="rgba(243,238,227,.7)">{l}</text>;
        })}
      </svg>
      <Body d={d - bt(1)} lines={DATA.hourLines} y={1400} size={44} color={C.cream} />
    </AbsoluteFill>
  );
};

const Guess: React.FC<P> = ({d}) => {
  const n = Math.floor(d / BEAT);
  return (
    <AbsoluteFill style={{background: C.ink}}>
      <Header d={d} color={C.cream} />
      <Label d={d - 0.05} text={T.modelLabel} y={360} color={C.sun} />
      <Display d={d - 0.1} lines={[T.guess]} y={410} size={170} color={C.cream} />
      {DATA.models.slice(0, 4).map((m, i) => {
        const shake = Math.sin(d * 50 + i * 2) * 8 * ip(d, [0.6, 1.8], [0, 1]);
        const g = snap(ip(d - 0.1 - i * 0.08, [0, 0.4], [0, 1]));
        return (
          <div key={m[0]} style={{position: 'absolute', left: 64, top: 640 + i * 120, width: 952 * g, height: 96, borderRadius: 20, background: mix(C.ink, C.cream, 0.1), transform: `translateX(${shake}px)`, display: 'flex', alignItems: 'center', padding: '0 28px', boxSizing: 'border-box', gap: 24, overflow: 'hidden'}}>
            <span style={{fontFamily: MONO, fontWeight: 700, fontSize: 36, color: C.sun}}>{i + 1}</span>
            <span style={{width: 260 - i * 30, height: 38, borderRadius: 6, background: C.cream}} />
          </div>
        );
      })}
      {n >= 1 && n <= 3 ? (
        <div style={{position: 'absolute', left: 0, right: 0, top: 1120, textAlign: 'center', fontFamily: DISPLAY, fontWeight: 800, fontStretch: '75%', fontSize: 300, lineHeight: 1, color: C.sun, transform: `scale(${1.4 - 0.4 * EASE.out(ip(d - n * BEAT, [0, 0.25], [0, 1]))})`}}>{4 - n}</div>
      ) : null}
    </AbsoluteFill>
  );
};

const Model: React.FC<P> = ({d, t}) => {
  const rest = DATA.models.slice(1, 5);
  return (
    <AbsoluteFill style={{background: C.sun}}>
      <Star d={d} x={850} y={600} r={330} color="#FFE19A" n={9} inner={0.5} spin={12} />
      <Circle d={d - BEAT} x={90} y={1650} r={170} color={C.violet} />
      <Spark3D t={t} d={d - BEAT * 0.5} x={930} y={860} size={340} speed={1.4} />
      <Header d={d} color={C.ink} mark={C.ink} />
      <Label d={d - 0.05} text={T.modelLabel} y={360} color={C.ink} />
      <Display d={d - 0.1} lines={[DATA.models[0][0]]} y={420} size={330} color={C.ink} stagger={0} />
      <Body d={d - BEAT * 2} lines={DATA.modelLines} y={760} size={54} color={C.ink} weight={700} right={300} />
      {rest.length ? <Label d={d - bt(1)} text={T.lineup} y={990} color={C.ink} size={28} /> : null}
      {rest.map(([name, v, lab], i) => {
        const at = bt(1, 1) + i * BEAT;
        const g = snap(ip(d - at, [0, 0.5], [0, 1]));
        const w = Math.max(14, (v / 100) * 560) * g;
        return (
          <div key={name} style={{position: 'absolute', left: 64, right: 64, top: 1060 + i * 96, height: 70, display: 'flex', alignItems: 'center', opacity: ip(d - at, [0, 0.2], [0, 1]), fontFamily: DISPLAY, fontWeight: 700, fontSize: 46, color: C.ink}}>
            <span style={{width: 250}}>{`${i + 2}. ${name}`}</span>
            <div style={{flex: 1, height: 44, borderRadius: 12, background: 'rgba(22,20,18,.14)', position: 'relative', overflow: 'hidden'}}>
              <div style={{position: 'absolute', left: 0, top: 0, bottom: 0, width: w, borderRadius: 12, background: C.ink}} />
            </div>
            <span style={{width: 120, textAlign: 'right', fontFamily: MONO, fontSize: 34}}>{lab}</span>
          </div>
        );
      })}
      <AbsoluteFill style={{background: 'white', opacity: ip(d, [0, 0.2], [1, 0])}} />
    </AbsoluteFill>
  );
};

const BigDay: React.FC<P> = ({d}) => (
  <AbsoluteFill style={{background: C.sky}}>
    <Flower d={d - 0.1} x={880} y={1260} r={300} color={C.cream} lobes={8} spin={30} />
    <Header d={d} color={C.ink} mark={C.ink} />
    <Label d={d - 0.05} text={T.bigdayLabel} y={360} color={C.ink} />
    <Display d={d - 0.1} lines={[DATA.bigDayLabel]} y={420} size={300} color={C.ink} />
    <Odometer d={d - BEAT} value={DATA.bigDayHours} y={800} size={300} color={C.violet} maxW={340} />
    <Display d={d - BEAT * 1.6} lines={T.bigdayPost} x={430} y={830} size={120} color={C.ink} />
  </AbsoluteFill>
);

const Receipts: React.FC<P> = ({d}) => {
  const looks = [
    {bg: C.ink, fg: C.cream, num: C.lime}, {bg: C.cream, fg: C.ink}, {bg: C.orange, fg: C.ink},
    {bg: C.pink, fg: C.ink}, {bg: C.ink, fg: C.cream, num: C.lime}, {bg: C.sky, fg: C.ink},
  ];
  return (
    <AbsoluteFill style={{background: C.violet}}>
      <Header d={d} color={C.cream} mark={C.lime} />
      <Label d={d - 0.05} text={T.receiptsLabel} y={360} color={C.cream} />
      <Display d={d - 0.1} lines={T.receiptsTitle} y={410} size={118} color={C.mint} />
      {DATA.receipts.map((c, i) => {
        const L = looks[i % looks.length];
        const col = i % 2, row = Math.floor(i / 2);
        const at = BEAT * (1 + i * 0.75);
        if (d < at) return null;
        const s = sp(d - at, 12, 210);
        return (
          <div key={c.l} style={{position: 'absolute', left: 64 + col * 486, top: 660 + row * 270, width: 466, height: 250, borderRadius: 30, background: L.bg, color: L.fg, padding: '26px 30px', boxSizing: 'border-box', transform: `scale(${s}) rotate(${(1 - s) * (col ? 8 : -8)}deg)`}}>
            <div style={{fontFamily: DISPLAY, fontWeight: 800, fontStretch: '85%', fontSize: 92, lineHeight: 1, letterSpacing: '-0.03em', color: L.num ?? L.fg}}>{c.n}</div>
            <div style={{fontFamily: DISPLAY, fontWeight: 700, fontSize: fitSize(c.l, 400, 38, 100, 700), marginTop: 8, whiteSpace: 'nowrap'}}>{c.l}</div>
            <div style={{fontFamily: MONO, fontSize: 22, marginTop: 30, opacity: 0.75}}>{c.foot}</div>
          </div>
        );
      })}
    </AbsoluteFill>
  );
};

const Langs: React.FC<P> = ({d}) => (
  <AbsoluteFill style={{background: C.forest}}>
    {[0, 1, 2, 3].map((i) => (
      <div key={i} style={{position: 'absolute', left: 300 + i * 30, top: 1530 + i * 70, width: 900, height: 34, borderRadius: 17, background: mix(C.sun, C.forest, 0.25), opacity: 0.8, transform: `rotate(-14deg) translateX(${(1 - snap(ip(d - i * 0.06, [0, 0.5], [0, 1]))) * 900 - ((d * 30) % 60)}px)`}} />
    ))}
    <Header d={d} color={C.mint} mark={C.lime} />
    <Label d={d - 0.05} text={T.langsLabel} y={360} color={C.mint} />
    <Display d={d - 0.1} lines={T.langsTitle} y={410} size={130} color={C.lime} />
    {DATA.langs.slice(0, 4).map(([l, , edits], i) => {
      const at = BEAT * (1.5 + i);
      const s = snap(ip(d - at, [0, 0.4], [0, 1]));
      return (
        <div key={l} style={{position: 'absolute', left: 64, top: 720 + i * 160, display: 'flex', alignItems: 'baseline', gap: 40, opacity: ip(d - at, [0, 0.15], [0, 1]), transform: `translateX(${(1 - s) * -120}px)`}}>
          <span style={{fontFamily: MONO, fontWeight: 700, fontSize: 60, color: C.sun}}>{i + 1}</span>
          <div>
            <div style={{fontFamily: DISPLAY, fontWeight: 800, fontStretch: '85%', fontSize: 92, lineHeight: 1, color: C.cream, letterSpacing: '-0.02em'}}>{l}</div>
            <div style={{fontFamily: MONO, fontSize: 26, color: C.mint, marginTop: 6}}>{edits}</div>
          </div>
        </div>
      );
    })}
    <Body d={d - bt(1, 2)} lines={[DATA.langLine]} y={1380} size={46} color={C.mint} />
  </AbsoluteFill>
);

const Chats: React.FC<P> = ({d, t}) => {
  const ch = DATA.chats!;
  const peak = ch.months.length ? ch.months.reduce((a, b) => (b[1] > a[1] ? b : a)) : null;
  const peakX = peak ? 64 + ch.months.indexOf(peak) * (Math.min(160, (952 - 16 * (ch.months.length - 1)) / ch.months.length) + 16) : 0;
  return (
    <AbsoluteFill style={{background: C.cream}}>
      <Shapes3D t={t + 2} d={d - 0.2} flip opacity={0.95} />
      <Header d={d} color={C.ink} />
      <Label d={d - 0.05} text={T.chatsLabel} y={360} color={C.ink} />
      <Odometer d={d - 0.1} value={`${ch.total}`} y={410} size={330} color={C.violet} maxW={400} />
      <Display d={d - BEAT} lines={ch.post} x={480} y={460} size={140} color={C.ink} />
      {ch.months.length ? <Bars d={d} items={ch.months} base={1300} hMax={360} delay={BEAT * 1.5} step={0.05} hiColor={C.orange} color={C.ink} labelColor={C.ink} fmt={(v) => `${v}`} small /> : null}
      {peak ? (
        <Star d={d - bt(1)} x={peakX > 540 ? 300 : 780} y={830} r={95} color={C.orange} n={14} inner={0.7}>
          <div style={{fontFamily: MONO, fontWeight: 700, fontSize: 26, color: C.cream, textAlign: 'center', lineHeight: 1.1}}>{T.peak}<br />{peak[0]}</div>
        </Star>
      ) : null}
      <Body d={d - bt(1, 1)} lines={[ch.note]} y={1390} size={38} color={C.ink} weight={500} />
    </AbsoluteFill>
  );
};

const Type: React.FC<P> = ({d}) => {
  const letters = DATA.typeTiles; // words of the type, joined; '' marks a gap
  const lock = snap(ip(d, [BEAT, BEAT * 2], [0, 1]));
  const burst = ip(d, [BEAT * 5.5, BEAT * 6, BEAT * 7], [0, 1, 0]);
  const tile = Math.min(80, Math.floor(952 / Math.max(1, letters.length) - 8));
  const gap = 8;
  const rowW = letters.length * (tile + gap) - gap;
  return (
    <AbsoluteFill style={{background: C.night}}>
      <Glow d={d} colors={[C.sun, C.orange + '88']} />
      <Header d={d} color={C.cream} />
      <Label d={d - 0.05} text={T.typeLabel} y={360} color={C.sun} />
      {letters.map((ch, i) => {
        if (!ch) return null;
        const k = 1 - lock + burst * 0.6;
        const x = (1080 - rowW) / 2 + i * (tile + gap) + (rnd(i, 3) - 0.5) * 900 * k;
        const y = 470 + (rnd(i, 7) - 0.5) * 500 * k;
        const r = (rnd(i, 9) - 0.5) * 200 * k;
        return (
          <div key={i} style={{position: 'absolute', left: x, top: y, width: tile, height: tile * 1.2, borderRadius: tile / 5, background: 'rgba(243,238,227,.12)', border: '2px solid rgba(243,238,227,.28)', display: 'flex', alignItems: 'center', justifyContent: 'center', fontFamily: DISPLAY, fontWeight: 800, fontStretch: '85%', fontSize: tile * 0.82, color: C.cream, transform: `rotate(${r}deg) scale(${sp(d - i * 0.03, 12, 220)})`}}>{ch}</div>
        );
      })}
      <Display d={d - BEAT * 2.2} lines={DATA.typeLines} y={680} size={170} color={C.cream} stagger={0.12} hi={{1: C.sun}} />
      <Body d={d - bt(1, 1)} lines={DATA.typeLineSplit} y={1250} size={50} color={C.cream} />
    </AbsoluteFill>
  );
};

const Summary: React.FC<P> = ({d, t}) => {
  const ap = (i: number) => EASE.out(ip(d - 0.2 - i * 0.07, [0, 0.35], [0, 1]));
  const fade = (i: number): React.CSSProperties => ({opacity: ap(i), transform: `translateY(${(1 - ap(i)) * 40}px)`});
  const colHead = (s: string) => <div style={{fontFamily: MONO, fontWeight: 700, fontSize: 22, letterSpacing: '0.14em', color: C.ink}}>{s}</div>;
  return (
    <AbsoluteFill style={{background: C.orange}}>
      <Circle d={d} x={960} y={360} r={220} color="#2A1A12" />
      <Spark3D t={t} d={d - 0.3} x={950} y={370} size={320} speed={0.8} />
      <Label d={d - 0.05} text={`Claude Wrapped ${DATA.year}`} y={290} color={C.ink} size={26} />
      <Display d={d - 0.1} lines={DATA.summaryTitle} y={345} size={118} color={C.ink} maxW={680} />
      <div style={{position: 'absolute', left: 64, right: 64, top: 600, height: 196, borderRadius: 30, background: C.ink, padding: '24px 32px', boxSizing: 'border-box', ...fade(1)}}>
        <div style={{fontFamily: MONO, fontWeight: 700, fontSize: 22, letterSpacing: '0.14em', color: C.cream}}>{T.sumType}</div>
        <div style={{fontFamily: DISPLAY, fontWeight: 800, fontStretch: '80%', fontSize: fitSize(DATA.typeName, 880, 84, 80), color: C.cream, lineHeight: 1.05, marginTop: 6, whiteSpace: 'nowrap'}}>{DATA.typeName}</div>
        <div style={{fontFamily: MONO, fontSize: 22, color: C.claude, marginTop: 6}}>{DATA.summarySub}</div>
      </div>
      <div style={{position: 'absolute', left: 64, top: 820, width: 440, ...fade(2)}}>
        {colHead(T.sumModels)}
        {DATA.models.slice(0, 3).map((m, i) => <div key={m[0]} style={{fontFamily: DISPLAY, fontWeight: 700, fontSize: 42, color: C.ink, marginTop: 4}}>{`${i + 1}  ${m[0]}`}</div>)}
      </div>
      {DATA.langs.length ? (
        <div style={{position: 'absolute', left: 560, top: 820, width: 440, ...fade(3)}}>
          {colHead(T.sumLangs)}
          {DATA.langs.slice(0, 3).map(([l], i) => <div key={l} style={{fontFamily: DISPLAY, fontWeight: 700, fontSize: 42, color: C.ink, marginTop: 4}}>{`${i + 1}  ${l}`}</div>)}
        </div>
      ) : null}
      {DATA.summaryTiles.map(([v, l], i) => {
        const col = i % 2, row = Math.floor(i / 2);
        return (
          <div key={l} style={{position: 'absolute', left: 64 + col * 486, top: 1058 + row * 138, width: 466, height: 124, borderRadius: 22, background: mix(C.orange, C.ink, 0.12), padding: '14px 24px', boxSizing: 'border-box', ...fade(4 + i)}}>
            <div style={{fontFamily: DISPLAY, fontWeight: 800, fontStretch: '85%', fontSize: 62, lineHeight: 1, color: C.ink, letterSpacing: '-0.02em'}}>{v}</div>
            <div style={{fontFamily: MONO, fontWeight: 700, fontSize: 20, letterSpacing: '0.12em', color: C.ink, marginTop: 8, textTransform: 'uppercase'}}>{l}</div>
          </div>
        );
      })}
      <div style={{position: 'absolute', left: 64, right: 64, top: 1478, borderTop: '2px solid rgba(22,20,18,.3)', paddingTop: 14, display: 'flex', justifyContent: 'space-between', fontFamily: MONO, fontWeight: 700, fontSize: 20, letterSpacing: '0.12em', color: C.ink, ...fade(10)}}>
        <span style={{display: 'flex', alignItems: 'center', gap: 10}}><svg width={26} height={26} viewBox="0 0 24 24"><path d={CLAUDE_PATH} fill={C.ink} /></svg>{T.madeWith}</span>
        <span>#CLAUDEWRAPPED</span>
      </div>
    </AbsoluteFill>
  );
};

const First: React.FC<P> = ({d}) => {
  const text = DATA.firstPrompt as string;
  const fs = text.length < 50 ? 76 : text.length < 100 ? 62 : 52;
  const start = BEAT * 1.5;
  const n = Math.floor(ip(d - start, [0, Math.min(2.6, text.length * 0.03)], [0, text.length]));
  const blink = Math.floor(d * 2.5) % 2 === 0 || n < text.length;
  const pop = EASE.back(ip(d - start + 0.25, [0, 0.4], [0, 1]));
  return (
    <AbsoluteFill style={{background: C.cream}}>
      <Flower d={d - 0.2} x={960} y={1700} r={260} color={C.violet} lobes={6} />
      <Header d={d} color={C.ink} mark={C.claude} />
      <Label d={d - 0.1} text={T.firstLabel} y={360} color={C.ink} />
      <Display d={d - 0.2} lines={T.firstTitle} y={420} size={130} color={C.ink} />
      <div style={{position: 'absolute', left: 64, top: 720, width: 952, borderRadius: 48, borderBottomLeftRadius: 8, background: C.ink, padding: '44px 52px', boxSizing: 'border-box', transform: `scale(${pop})`, transformOrigin: '0% 100%'}}>
        <div style={{fontFamily: DISPLAY, fontWeight: 700, fontStretch: '100%', fontSize: fs, lineHeight: 1.16, letterSpacing: '-0.01em', color: C.cream, minHeight: fs * 1.16}}>
          {text.slice(0, n)}<span style={{color: C.claude, opacity: blink ? 1 : 0}}>▍</span>
        </div>
      </div>
      <Body d={d - start - 0.6} lines={[DATA.firstLine]} y={1440} size={40} color={C.ink} />
    </AbsoluteFill>
  );
};

const Cost: React.FC<P> = ({d, t}) => (
  <AbsoluteFill style={{background: C.lime}}>
    <Circle d={d} x={180} y={1560} r={300} color={mix(C.lime, C.ink, 0.12)} beat />
    <Shapes3D t={t} d={d - 0.2} flip opacity={0.9} />
    <Star d={d - BEAT} x={900} y={560} r={90} color={C.ink} n={8} inner={0.5} />
    <Header d={d} color={C.ink} mark={C.ink} />
    <Label d={d - 0.1} text={T.costLabel} y={360} color={C.ink} />
    <Display d={d - 0.2} lines={T.costPre} y={420} size={110} color={C.ink} maxW={760} />
    <Odometer d={d - BEAT * 2} value={DATA.cost} y={720} size={300} color={C.ink} maxW={780} />
    <Body d={d - bt(1, 2)} lines={DATA.costLines} y={1120} size={44} color={C.ink} />
  </AbsoluteFill>
);

const Skills: React.FC<P> = ({d}) => (
  <AbsoluteFill style={{background: C.sun}}>
    <Circle d={d - 0.1} x={1010} y={1640} r={300} color={C.orange} beat />
    <Header d={d} color={C.ink} mark={C.ink} />
    <Label d={d - 0.05} text={T.skillsLabel} y={360} color={C.ink} />
    <Display d={d - 0.1} lines={T.skillsTitle} y={410} size={130} color={C.ink} />
    {(DATA.skills as [string, number, string][]).map(([name, , runs], i) => {
      const at = BEAT * (1.5 + i);
      const s = snap(ip(d - at, [0, 0.4], [0, 1]));
      return (
        <div key={name} style={{position: 'absolute', left: 64, top: 720 + i * 160, display: 'flex', alignItems: 'baseline', gap: 40, opacity: ip(d - at, [0, 0.15], [0, 1]), transform: `translateX(${(1 - s) * -120}px)`}}>
          <span style={{fontFamily: MONO, fontWeight: 700, fontSize: 60, color: C.violet}}>{i + 1}</span>
          <div>
            <div style={{fontFamily: DISPLAY, fontWeight: 800, fontStretch: '85%', fontSize: fitSize(name, 860, 92, 85), lineHeight: 1, color: C.ink, letterSpacing: '-0.02em', whiteSpace: 'nowrap'}}>{name}</div>
            <div style={{fontFamily: MONO, fontSize: 26, color: C.ink, opacity: 0.75, marginTop: 6}}>{runs}</div>
          </div>
        </div>
      );
    })}
    <Body d={d - bt(1, 2)} lines={[DATA.skillLine]} y={1380} size={46} color={C.ink} />
  </AbsoluteFill>
);

const SLIDES: Record<string, React.FC<P>> = {first: First, cost: Cost, skills: Skills, intro: Intro, since: Since, heat: Heat, ask: Ask, hours: Hours, months: Months, clock: Clock, guess: Guess, model: Model, bigday: BigDay, receipts: Receipts, langs: Langs, chats: Chats, type: Type, summary: Summary};

/* ---------------- transitions ---------------- */

type Kind = 'cut' | 'iris' | 'bars' | 'star' | 'up' | 'zoom' | 'diag' | 'left';
const TL = 0.42;

const starPoly = (k: number, cx: number, cy: number, rot: number) => {
  const R = k * 2600;
  return `polygon(${Array.from({length: 20}, (_, i) => {
    const a = (i / 20) * Math.PI * 2 + rot;
    const r = i % 2 ? R * 0.6 : R;
    return `${(cx + Math.cos(a) * r).toFixed(1)}px ${(cy + Math.sin(a) * r).toFixed(1)}px`;
  }).join(',')})`;
};

const Transition: React.FC<{kind: Kind; k: number; a: React.ReactNode; b: React.ReactNode; from: number[]}> = ({kind, k, a, b, from}) => {
  const e = snap(k);
  const [fx, fy] = from;
  switch (kind) {
    case 'iris':
      return <><AbsoluteFill style={{transform: `scale(${1 + e * 0.08})`}}>{a}</AbsoluteFill><AbsoluteFill style={{clipPath: `circle(${e * 2300}px at ${fx}px ${fy}px)`}}>{b}</AbsoluteFill></>;
    case 'star':
      return <><AbsoluteFill>{a}</AbsoluteFill><AbsoluteFill style={{clipPath: starPoly(e, fx, fy, e * 1.5)}}>{b}</AbsoluteFill></>;
    case 'bars':
      return (
        <>
          <AbsoluteFill>{a}</AbsoluteFill>
          {[0, 1, 2, 3, 4].map((i) => {
            const p = snap(ip(k, [i * 0.08, i * 0.08 + 0.68], [0, 1]));
            return <AbsoluteFill key={i} style={{clipPath: `inset(${(1 - p) * 100}% ${(4 - i) * 20}% 0 ${i * 20}%)`}}>{b}</AbsoluteFill>;
          })}
        </>
      );
    case 'up':
      return <><AbsoluteFill style={{transform: `translateY(${-e * 1920 * 0.35}px) scale(${1 - e * 0.1})`, filter: `brightness(${1 - e * 0.5})`}}>{a}</AbsoluteFill><AbsoluteFill style={{transform: `translateY(${(1 - e) * 1920}px)`, borderRadius: (1 - e) * 60, overflow: 'hidden'}}>{b}</AbsoluteFill></>;
    case 'left':
      return <><AbsoluteFill style={{transform: `translateX(${-e * 1080 * 0.4}px)`, filter: `brightness(${1 - e * 0.5})`}}>{a}</AbsoluteFill><AbsoluteFill style={{transform: `translateX(${(1 - e) * 1080}px) rotate(${(1 - e) * 6}deg)`, transformOrigin: '0 100%'}}>{b}</AbsoluteFill></>;
    case 'zoom':
      return <><AbsoluteFill style={{transform: `scale(${1 + e * 2.5})`, opacity: 1 - ip(k, [0.3, 0.7], [0, 1]), filter: `blur(${e * 14}px)`}}>{a}</AbsoluteFill><AbsoluteFill style={{transform: `scale(${0.4 + 0.6 * e})`, opacity: ip(k, [0.25, 0.6], [0, 1])}}>{b}</AbsoluteFill></>;
    case 'diag':
      return <><AbsoluteFill>{a}</AbsoluteFill><AbsoluteFill style={{clipPath: `polygon(0 ${(1 - e) * 200 - 100}%, 100% ${(1 - e) * 200}%, 100% 100%, 0 100%)`}}>{b}</AbsoluteFill></>;
    default:
      return <>{b}</>;
  }
};

export const Reel: React.FC = () => {
  const f = useCurrentFrame();
  const t = f / FPS;
  const ready = useMyFonts();
  if (!ready) return null;
  let i = TIMELINE.length - 1;
  while (i > 0 && TIMELINE[i].at > t) i--;
  const cur = TIMELINE[i];
  const d = t - cur.at;
  const Cur = SLIDES[cur.id];
  let content: React.ReactNode = <Cur d={d} t={t} />;
  if (i > 0 && cur.kind !== 'cut' && d < TL) {
    const prev = TIMELINE[i - 1];
    const Prev = SLIDES[prev.id];
    content = <Transition kind={cur.kind as Kind} k={d / TL} from={cur.from} a={<Prev d={t - prev.at} t={t} />} b={content} />;
  }
  return (
    <AbsoluteFill lang={DATA.lang} style={{background: C.ink, overflow: 'hidden'}}>
      {content}
      <Grain t={t} />
    </AbsoluteFill>
  );
};
