// Shot-based story video: several moving pictures per scene, with effects drawn in code.
// Story.jsx stays for episodes without shots. All times here are seconds from the start of the video;
// effect coordinates are pixels of the 1080x1920 frame before the camera moves.
import { AbsoluteFill, Audio, Easing, Img, interpolate, random, staticFile, useCurrentFrame, useVideoConfig } from "remotion";
import { useFonts } from "./fonts";

const W = 1080;
const H = 1920;
const clamp = (v, a = 0, b = 1) => Math.min(b, Math.max(a, v));
const ramp = (t, from, to) => clamp((t - from) / Math.max(0.001, to - from));
const ease = Easing.inOut(Easing.sin);
const FULL = { position: "absolute", left: 0, top: 0, width: W, height: H };
const IMG = { ...FULL, objectFit: "cover" };

// Camera keys: [progress, scale, x, y, rotation]. The picture never leaves a gap at the edges.
const camera = (keys, p, t) => {
  let i = 0;
  while (i < keys.length - 2 && p > keys[i + 1][0]) i++;
  const [a, b] = [keys[i], keys[i + 1] || keys[i]];
  const k = ease(ramp(p, a[0], b[0]));
  const v = [1, 2, 3, 4].map((n) => (a[n] || 0) + ((b[n] || 0) - (a[n] || 0)) * k);
  const [scale, x, y, rot] = v;
  const mx = Math.max(0, ((scale - 1) * W) / 2 - Math.abs(rot) * 17);
  const my = Math.max(0, ((scale - 1) * H) / 2 - Math.abs(rot) * 10);
  const hx = Math.sin(t * 1.3) * 2.5 + Math.sin(t * 2.9) * 1.2;
  const hy = Math.cos(t * 1.1) * 2.5 + Math.sin(t * 2.3) * 1.2;
  return `translate(${clamp(x + hx, -mx, mx)}px, ${clamp(y + hy, -my, my)}px) rotate(${rot}deg) scale(${scale})`;
};

const PARTICLES = {
  // size, speed in px/s (x, y), wobble, color, soft
  dust: { size: [2, 6], v: [14, -10], w: 18, color: "#aebfd6", opacity: 0.55 },
  sand: { size: [2, 5], v: [260, -30], w: 26, color: "#8f8a80", opacity: 0.6, stretch: 5 },
  embers: { size: [3, 8], v: [20, -120], w: 30, color: "#ffab45", opacity: 0.95, glow: true },
  gold: { size: [2, 7], v: [8, -55], w: 40, color: "#ffd36b", opacity: 0.9, glow: true },
  sparks: { size: [2, 5], v: [0, 0], w: 0, color: "#ffe9b0", opacity: 1, glow: true, burst: true },
  gas: { size: [90, 220], v: [35, -22], w: 40, color: "#b9c4c0", opacity: 0.16, blur: true },
  snow: { size: [2, 4], v: [-40, 22], w: 12, color: "#dfe8ff", opacity: 0.5 },
};

const Particles = ({ fx, t, since }) => {
  const kind = PARTICLES[fx.kind];
  const [x0, y0, x1, y1] = fx.area || [0, 0, W, H];
  const bw = x1 - x0;
  const bh = y1 - y0;
  const speed = fx.speed ?? 1;
  return (
    <svg width={W} height={H} style={{ ...FULL, mixBlendMode: kind.blur ? "normal" : "screen" }}>
      {Array.from({ length: fx.n || 60 }, (_, i) => {
        const r = (k) => random(`${fx.kind}-${fx.seed || 0}-${i}-${k}`);
        const depth = 0.45 + r("d");
        const size = (kind.size[0] + (kind.size[1] - kind.size[0]) * r("s")) * depth;
        const color = fx.color || kind.color;
        let x;
        let y;
        let opacity = kind.opacity * (0.5 + 0.5 * r("o"));
        if (kind.burst) {
          const age = since - r("a") * 0.25;
          if (age < 0 || age > 0.9) return null;
          const angle = r("g") * Math.PI * 2;
          const v = 250 + 750 * r("v");
          x = fx.x + Math.cos(angle) * v * age;
          y = fx.y + Math.sin(angle) * v * age + 700 * age * age;
          opacity *= 1 - age / 0.9;
          return <line key={i} x1={x} y1={y} x2={x - Math.cos(angle) * 26} y2={y - Math.sin(angle) * 26} stroke={color} strokeWidth={size} strokeLinecap="round" opacity={opacity} />;
        }
        const vx = (fx.vx ?? kind.v[0]) * depth * speed;
        const vy = (fx.vy ?? kind.v[1]) * depth * speed;
        const wrap = (v, size) => ((v % size) + size) % size;
        x = x0 + wrap(r("x") * bw + vx * t + Math.sin(t * (0.6 + r("f")) + r("p") * 7) * kind.w, bw);
        y = y0 + wrap(r("y") * bh + vy * t + Math.cos(t * (0.5 + r("q")) + r("u") * 7) * kind.w * 0.5, bh);
        // fade near the borders of the area so particles do not pop in
        opacity *= Math.min(1, (x - x0) / 80, (x1 - x) / 80, (y - y0) / 80, (y1 - y) / 80);
        if (kind.blur) return <circle key={i} cx={x} cy={y} r={size} fill="url(#soft)" opacity={opacity * 2.2} />;
        return (
          <g key={i} opacity={Math.max(0, opacity)}>
            {kind.glow && <circle cx={x} cy={y} r={size * 2.6} fill={color} opacity={0.18} />}
            <ellipse cx={x} cy={y} rx={(size / 2) * (kind.stretch || 1)} ry={size / 2} fill={color} />
          </g>
        );
      })}
      <defs>
        <radialGradient id="soft">
          <stop offset="0%" stopColor={kind.color} stopOpacity="0.6" />
          <stop offset="100%" stopColor={kind.color} stopOpacity="0" />
        </radialGradient>
      </defs>
    </svg>
  );
};

// A jagged line from a to b: halves are bent again and again, each time less (like lightning).
const jagged = (seed, a, b, depth, spread) => {
  let points = [a, b];
  for (let level = 0; level < depth; level++) {
    const next = [points[0]];
    for (let i = 1; i < points.length; i++) {
      const [[px, py], [qx, qy]] = [points[i - 1], points[i]];
      const length = Math.hypot(qx - px, qy - py) || 1;
      const off = ((random(`${seed}-${level}-${i}`) - 0.5) * spread) / 1.9 ** level;
      next.push([(px + qx) / 2 - ((qy - py) / length) * off, (py + qy) / 2 + ((qx - px) / length) * off], points[i]);
    }
    points = next;
  }
  return points.map(([x, y], i) => `${i ? "L" : "M"}${x},${y}`).join(" ");
};

const Arcs = ({ fx, frame }) => {
  const step = Math.floor(frame / 3);
  return (
    <svg width={W} height={H} style={{ ...FULL, mixBlendMode: "screen" }}>
      {Array.from({ length: fx.n || 4 }, (_, i) => {
        const r = (k) => random(`arc-${i}-${step}-${k}`);
        if (r("on") < (fx.gap ?? 0.35)) return null;
        const [low, high] = fx.sweep || [0, 360];
        const angle = ((low + r("a") * (high - low)) * Math.PI) / 180;
        const from = [fx.x + Math.cos(angle) * fx.r * 0.5, fx.y + Math.sin(angle) * fx.r * 0.4];
        const to = [fx.x + Math.cos(angle + r("b") - 0.5) * fx.r * (1 + r("c")), fx.y + Math.sin(angle + r("b") - 0.5) * fx.r * (0.8 + r("e"))];
        const d = jagged(`${i}-${step}`, from, to, 5, fx.r * 0.3);
        const color = fx.color || "#cfe4ff";
        return (
          <g key={i} fill="none" strokeLinecap="round">
            <path d={d} stroke={color} strokeWidth={11} opacity={0.18} />
            <path d={d} stroke={color} strokeWidth={4} opacity={0.55} />
            <path d={d} stroke="white" strokeWidth={1.5} />
          </g>
        );
      })}
    </svg>
  );
};

// Glowing cracks that grow along the given polylines.
const Cracks = ({ fx, k }) => (
  <svg width={W} height={H} style={{ ...FULL, mixBlendMode: "screen" }}>
    {fx.paths.map((points, i) => {
      const d = points.slice(1).map((p, j) => jagged(`crack-${i}-${j}`, points[j], p, 4, 34)).join(" ");
      const grow = clamp(k * 1.3 - (i % 3) * 0.12);
      const color = fx.color || "#ffc54d";
      return (
        <g key={i} fill="none" strokeLinecap="round" pathLength="1">
          {[[14, 0.2], [6, 0.6], [2, 1]].map(([width, opacity]) => (
            <path key={width} d={d} pathLength="1" stroke={width === 2 ? "#fff3cf" : color} strokeWidth={width} opacity={opacity * (grow > 0 ? 1 : 0)} strokeDasharray="1 1" strokeDashoffset={1 - grow} />
          ))}
        </g>
      );
    })}
  </svg>
);

const spot = (x, y, rx, ry, color, extra = {}) => (
  <div style={{ position: "absolute", left: x - rx, top: y - ry, width: rx * 2, height: ry * 2, borderRadius: "50%", background: `radial-gradient(closest-side, ${color}, transparent)`, mixBlendMode: "screen", ...extra }} />
);

// One effect. `from`/`to` are absolute seconds resolved by story.py; `now` is the (possibly frozen) time.
const Effect = ({ fx, now, frame, shot }) => {
  const from = fx.from ?? shot.start;
  const to = fx.to ?? shot.end;
  if (now < from - 0.001 || (fx.until !== undefined && now > fx.until)) return null;
  const k = ramp(now, from, to);
  const level = (fx.opacity ?? 1) * (fx.in === undefined ? 1 : ramp(now, from, from + fx.in));
  switch (fx.type) {
    case "particles":
      return <div style={{ ...FULL, opacity: level }}><Particles fx={fx} t={now} since={now - from} /></div>;
    case "glow": {
      const grow = fx.grow ? 0.35 + 0.65 * ramp(now, from, from + fx.grow) : 1;
      const pulse = 1 + (fx.pulse || 0) * Math.sin((now - from) * (fx.rate || 7));
      return (
        <div style={{ ...FULL, opacity: level * (fx.grow ? ramp(now, from, from + fx.grow) : 1), mixBlendMode: "screen" }}>
          {spot(fx.x, fx.y, fx.r * grow * pulse, (fx.ry || fx.r) * grow * pulse, fx.color || "#ffb92e")}
          {fx.core && spot(fx.x, fx.y, fx.core * grow, fx.core * grow, "#fff6d8")}
        </div>
      );
    }
    case "arcs":
      return <div style={{ ...FULL, opacity: level }}><Arcs fx={fx} frame={frame} /></div>;
    case "cracks":
      return <div style={{ ...FULL, opacity: level }}><Cracks fx={fx} k={k} /></div>;
    case "tint": {
      const a = fx.a ?? 0;
      const b = fx.b ?? 0.5;
      return <div style={{ ...FULL, background: fx.color, opacity: a + (b - a) * k, mixBlendMode: fx.blend || "color" }} />;
    }
    case "pulse": {
      const wave = Math.pow(0.5 + 0.5 * Math.sin((now - from) * (fx.rate || 5) - 1.5), 2);
      return <div style={{ ...FULL, background: fx.color || "#c2261f", opacity: (fx.opacity ?? 0.35) * wave, mixBlendMode: fx.blend || "screen" }} />;
    }
    case "flash": {
      const d = fx.dur || 0.3;
      return <div style={{ ...FULL, background: fx.color || "white", opacity: (fx.opacity ?? 0.85) * (1 - ramp(now, from, from + d)) }} />;
    }
    case "beam": {
      const x = fx.x + Math.sin(now * (fx.rate || 1.4)) * (fx.swing || 160);
      const y = fx.y + Math.cos(now * (fx.rate || 1.4) * 0.7) * (fx.swing || 160) * 0.4;
      return (
        <div style={{ ...FULL, opacity: level }}>
          <div style={{ ...FULL, background: `radial-gradient(circle ${fx.r * 2.6}px at ${x}px ${y}px, transparent 25%, rgba(0,0,0,${fx.dark ?? 0.65}))` }} />
          {spot(x, y, fx.r, fx.r, "rgba(190,215,255,0.35)")}
        </div>
      );
    }
    case "ring": {
      const r = 60 + (fx.r || 1100) * k;
      return (
        <svg width={W} height={H} style={{ ...FULL, mixBlendMode: "screen", filter: "blur(26px)" }}>
          <ellipse cx={fx.x} cy={fx.y} rx={r} ry={r * (fx.flat || 0.45)} fill="none" stroke={fx.color || "#ffc54d"} strokeWidth={90 * (1 - k) + 20} opacity={(1 - k) * level * 0.55} />
        </svg>
      );
    }
    case "boom": {
      // A silent explosion: a white core that swells into orange and keeps smouldering.
      const age = now - from;
      const size = fx.r * (0.25 + 0.75 * Easing.out(Easing.cubic)(ramp(age, 0, 0.7)));
      const fade = 1 - 0.65 * ramp(age, 0.3, 1.8);
      const flicker = 0.85 + 0.15 * random(`boom-${fx.x}-${Math.floor(frame / 2)}`);
      return (
        <div style={{ ...FULL, mixBlendMode: "screen", opacity: ramp(age, 0, 0.08) * fade * flicker }}>
          {spot(fx.x, fx.y, size, size, "rgba(255,120,30,0.95)")}
          {spot(fx.x, fx.y, size * 0.45, size * 0.45, "#fff3d0")}
          {spot(fx.x, fx.y, size * 1.5, size * 0.07, "rgba(255,215,150,0.8)")}
        </div>
      );
    }
    case "shadow": {
      const y = fx.y0 + (fx.y1 - fx.y0) * k;
      return <div style={{ ...FULL, background: `linear-gradient(to bottom, rgba(0,0,0,${fx.dark || 0.8}) ${y - 260}px, transparent ${y + 260}px)` }} />;
    }
    case "needle": {
      // Trembles from `from`, jumps at `jump`, lies still after `still`.
      const live = now < fx.still;
      const jump = now >= fx.jump && live ? Math.exp(-(now - fx.jump) * 3) * 38 : 0;
      const angle = live ? -18 + Math.sin(now * 23) * 4 + Math.sin(now * 7.3) * 6 + jump : -30 + 12 * Math.exp(-(now - fx.still) * 6);
      return (
        <svg width={W} height={H} style={FULL}>
          <g transform={`translate(${fx.x} ${fx.y}) rotate(${angle})`}>
            <line x1={0} y1={0} x2={0} y2={-fx.len} stroke="#ff6a4d" strokeWidth={7} strokeLinecap="round" />
            <circle r={13} fill="#1a1d22" stroke="#ff6a4d" strokeWidth={3} />
          </g>
        </svg>
      );
    }
    case "split": {
      const gone = fx.merge === undefined ? 0 : ramp(now, fx.merge, fx.merge + 0.6);
      const flicker = 0.85 + 0.15 * random(`split-${Math.floor(frame / 2)}`);
      return (
        <div style={{ ...FULL, mixBlendMode: "screen", opacity: (1 - gone) * flicker * level }}>
          {spot(fx.x, H * 0.45, 46 + 200 * gone, H * 0.6, "rgba(255,225,160,0.9)")}
          <div style={{ position: "absolute", left: fx.x - 2, top: 0, width: 4, height: H, background: "linear-gradient(transparent, #fff4d0 25%, #fff4d0 65%, transparent)" }} />
        </div>
      );
    }
    case "veil": {
      // A soft patch of darkness that thickens from `a` to `b`: hides a part of the picture.
      const a = fx.a ?? 0;
      const b = fx.b ?? 0.8;
      return <div style={{ position: "absolute", left: fx.x - fx.rx, top: fx.y - fx.ry, width: fx.rx * 2, height: fx.ry * 2, borderRadius: "50%", background: "radial-gradient(closest-side, #000 35%, transparent)", opacity: a + (b - a) * k }} />;
    }
    case "layer": {
      // A picture on black added with `screen`; each point lights one patch of it in turn.
      const scale = 1 + (fx.zoom || 0) * k;
      return (
        <div style={{ ...FULL, mixBlendMode: "screen" }}>
          {(fx.points || [null]).map((point, i) => {
            const start = from + (point ? point[2] : 0);
            const on = ramp(now, start, start + 0.12);
            const flicker = 0.78 + 0.22 * random(`layer-${i}-${Math.floor(frame / 3)}`);
            const mask = point ? `radial-gradient(circle ${point[3] || 280}px at ${point[0]}px ${point[1]}px, black 35%, transparent)` : undefined;
            return <Img key={i} src={staticFile(`media/${fx.img}`)} style={{ ...IMG, opacity: on * flicker * (fx.opacity ?? 1), transform: `scale(${scale + (point ? 0.05 * on : 0)})`, maskImage: mask, WebkitMaskImage: mask, mixBlendMode: "screen" }} />;
          })}
        </div>
      );
    }
    case "cutout": {
      // The same picture clipped to a soft ellipse and moved slightly on its own: cheap parallax.
      const e = ease(k);
      const [dx, dy, s] = [0, 1, 2].map((n) => fx.move0[n] + (fx.move1[n] - fx.move0[n]) * e);
      const bob = (fx.bob || 0) * Math.abs(Math.sin(now * 5.5));
      const mask = `radial-gradient(ellipse ${fx.rx}px ${fx.ry}px at ${fx.x}px ${fx.y}px, black 55%, transparent)`;
      return (
        <div style={{ ...FULL, transform: `translate(${dx}px, ${dy - bob}px) scale(${s})`, transformOrigin: `${fx.x}px ${fx.y}px` }}>
          <Img src={staticFile(`media/${shot.img}`)} style={{ ...IMG, maskImage: mask, WebkitMaskImage: mask }} />
        </div>
      );
    }
    case "stars": {
      return (
        <svg width={W} height={H} style={{ ...FULL, mixBlendMode: "screen" }}>
          {Array.from({ length: fx.n || 40 }, (_, i) => {
            const r = (n) => random(`star-${i}-${n}`);
            const twinkle = Math.max(0, Math.sin(now * (1.5 + 3 * r("f")) + r("p") * 7));
            return <circle key={i} cx={r("x") * W} cy={r("y") * (fx.h || 900)} r={1.2 + 2.4 * r("s")} fill="white" opacity={twinkle * 0.9} />;
          })}
        </svg>
      );
    }
    default:
      throw new Error(`unknown effect ${fx.type}`);
  }
};

const Shot = ({ shot, t, frame, opacity }) => {
  // `freeze` stops the camera and every effect at that moment.
  const now = shot.freeze !== undefined ? Math.min(t, shot.freeze) : t;
  const p = ramp(now, shot.start, shot.end);
  const move = camera(shot.cam || [[0, 1.04], [1, 1.12]], p, now);
  let shake = [0, 0];
  for (const s of shot.shake || []) {
    if (now >= s.at && now < s.at + s.dur) {
      const a = s.amp * (1 - (now - s.at) / s.dur);
      shake = [(random(`sx-${frame}`) - 0.5) * 2 * a, (random(`sy-${frame}`) - 0.5) * 2 * a];
    }
  }
  return (
    <AbsoluteFill style={{ opacity, overflow: "hidden" }}>
      <div style={{ ...FULL, transform: `translate(${shake[0]}px, ${shake[1]}px) ${move}`, filter: shot.filter }}>
        <Img src={staticFile(`media/${shot.img}`)} style={{ ...IMG, filter: shot.blur ? `blur(${shot.blur * (1 - p)}px)` : undefined }} />
        {(shot.fx || []).map((fx, i) => <Effect key={i} fx={fx} now={now} frame={shot.freeze !== undefined && t > shot.freeze ? Math.round(shot.freeze * 30) : frame} shot={shot} />)}
      </div>
    </AbsoluteFill>
  );
};

// Short chunks, broken after punctuation.
const chunks = (words) => {
  const out = [];
  let current = [];
  for (const word of words) {
    const length = current.reduce((n, w) => n + w.text.length + 1, 0) + word.text.length;
    if (current.length && (current.length === 4 || length > 24)) {
      out.push(current);
      current = [];
    }
    current.push(word);
    if (/[.!?…:,][»"]?$/.test(word.text)) {
      out.push(current);
      current = [];
    }
  }
  if (current.length) out.push(current);
  return out;
};

const Captions = ({ words, t }) => {
  const group = [...chunks(words)].reverse().find((g) => t >= g[0].start - 0.05);
  if (!group || t > group[group.length - 1].end + 0.7) return null;
  return (
    <div style={{ position: "absolute", top: 1340, left: 100, width: 830, display: "flex", flexWrap: "wrap", justifyContent: "center", gap: "0 16px" }}>
      {group.map((word, i) => {
        const spoken = t >= word.start - 0.03;
        const active = spoken && (i === group.length - 1 || t < group[i + 1].start - 0.03);
        return (
          <span key={i} style={{ fontSize: 58, lineHeight: 1.25, fontWeight: 800, color: word.color || (active ? "#9fd2ff" : "white"), opacity: spoken ? 1 : 0.55, filter: active && word.color ? "brightness(1.35)" : "none", WebkitTextStroke: "10px #05060a", paintOrder: "stroke fill", textShadow: "0 4px 18px rgba(0,0,0,0.9)" }}>
            {word.text}
          </span>
        );
      })}
    </div>
  );
};

const FLASH = { white: "#ffffff", gold: "#ffc342", red: "#d3251c" };

export const Cinema = ({ shots, scenes, endingStart }) => {
  useFonts();
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const t = frame / fps;
  const index = Math.max(0, shots.findLastIndex((s) => t >= s.start));
  const shot = shots[index];
  if (!shot) return <AbsoluteFill style={{ background: "#05060a" }} />;
  const next = shots[index + 1];
  const since = t - shot.start;
  const enter = shot.in || "cut";
  const dissolve = enter === "fade" ? ramp(since, 0, shot.inDur || 0.5) : 1;
  // "black": the previous shot dims out and this one comes up.
  let dark = enter === "black" ? 1 - ramp(since, 0, shot.inDur || 0.35) : 0;
  if (next?.in === "black") dark = Math.max(dark, ramp(t, next.start - (next.inDur || 0.35), next.start));
  const flash = FLASH[enter] ? 0.65 * (1 - ramp(since, 0, shot.inDur || 0.3)) : 0;
  const scene = [...scenes].reverse().find((s) => t >= s.start);
  const done = t >= endingStart;

  return (
    <AbsoluteFill style={{ background: "#05060a", fontFamily: "Montserrat, sans-serif" }}>
      <Audio src={staticFile("audio.wav")} />
      {!done && (
        <>
          {dissolve < 1 && index > 0 && <Shot shot={shots[index - 1]} t={shots[index - 1].end} frame={frame} opacity={1} />}
          <Shot key={index} shot={shot} t={t} frame={frame} opacity={dissolve} />
          <AbsoluteFill style={{ background: "radial-gradient(ellipse at 50% 42%, transparent 50%, rgba(0,0,0,0.65) 100%)" }} />
          <AbsoluteFill style={{ background: "linear-gradient(to bottom, transparent 60%, rgba(0,0,0,0.55) 72%, rgba(0,0,0,0.35) 85%, rgba(0,0,0,0.6))" }} />
          <AbsoluteFill style={{ background: "#000", opacity: dark }} />
          {flash > 0 && <AbsoluteFill style={{ background: FLASH[enter], opacity: flash }} />}
          {scene && <Captions words={scene.words} t={t} />}
        </>
      )}
    </AbsoluteFill>
  );
};
