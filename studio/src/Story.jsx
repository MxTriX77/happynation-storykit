import {
  AbsoluteFill, Audio, Img, interpolate, OffthreadVideo, Sequence, spring, staticFile,
  useCurrentFrame, useVideoConfig,
} from "remotion";
import { SCENES, Stars } from "./Scenes";
import { useFonts } from "./fonts";

// Safe zones: nothing readable in the top 150 px, right 130 px, bottom 400 px.
const LEFT = 60;
const WIDTH = 880;
const GOLD = "#ffd24a";

// Captions come in short chunks so they can be read at a glance.
const chunks = (words) => {
  const out = [];
  let current = [];
  for (const word of words) {
    const length = current.reduce((n, w) => n + w.text.length + 1, 0) + word.text.length;
    if (current.length && (current.length === 3 || length > 18)) {
      out.push(current);
      current = [];
    }
    current.push(word);
    if (/[.!?…:]$/.test(word.text)) {
      out.push(current);
      current = [];
    }
  }
  if (current.length) out.push(current);
  return out;
};

const CAPTION_TOP = 1200;

const Captions = ({ words, t, fps, top }) => {
  const groups = chunks(words);
  const group = [...groups].reverse().find((g) => t >= g[0].start - 0.05);
  if (!group) return null;
  const pop = spring({ frame: (t - group[0].start) * fps, fps, config: { damping: 13, mass: 0.4 } });
  return (
    <div style={{ position: "absolute", top, left: LEFT, width: WIDTH, display: "flex", flexWrap: "wrap", justifyContent: "center", gap: "0 22px", transform: `scale(${0.82 + 0.18 * pop})` }}>
      {group.map((word, i) => {
        const active = t >= word.start && (i === group.length - 1 || t < group[i + 1].start);
        return (
          <span key={i} style={{ fontSize: 82, lineHeight: 1.15, fontWeight: 800, textTransform: "uppercase", color: active ? GOLD : "white", WebkitTextStroke: "14px #05060a", paintOrder: "stroke fill" }}>
            {word.text}
          </span>
        );
      })}
    </div>
  );
};

const COVER = { width: "100%", height: "100%", objectFit: "cover" };

// A generated picture or clip supplied for the scene.
const Media = ({ scene, fps }) => (
  /\.(mp4|webm|mov)$/i.test(scene.media) ? (
    <Sequence from={Math.round(scene.start * fps)}>
      <OffthreadVideo muted={!scene.clipVolume} volume={scene.clipVolume || 0} src={staticFile(scene.media)} style={COVER} />
    </Sequence>
  ) : (
    <Img src={staticFile(scene.media)} style={COVER} />
  )
);

export const Story = ({ series, hook, credit, ending, scenes, endingStart, flash: cutFlash = true }) => {
  useFonts();
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const t = frame / fps;
  const done = t >= endingStart;
  const index = Math.max(0, scenes.findLastIndex((s) => t >= s.start));
  const scene = scenes[index];
  const captionTop = scene?.captionTop ?? CAPTION_TOP;
  if (!scene) return <AbsoluteFill style={{ background: "#05060a" }} />;

  const local = frame - scene.start * fps;
  const progress = Math.min(1, (t - scene.start) / (scene.end - scene.start));
  const Visual = SCENES[scene.visual];
  const cut = index > 0 && cutFlash;
  const flash = cut ? interpolate(local, [0, 5], [0.55, 0], { extrapolateLeft: "clamp", extrapolateRight: "clamp" }) : 0;
  const shake = cut ?interpolate(local, [0, 8], [14, 0], { extrapolateRight: "clamp" }) * Math.sin(local * 2.4) : 0;
  const card = spring({ frame: frame - endingStart * fps, fps, config: { damping: 12 } });

  return (
    <AbsoluteFill style={{ background: "#05060a", fontFamily: "Montserrat, sans-serif" }}>
      <Audio src={staticFile("audio.wav")} />
      <AbsoluteFill style={{ transform: `translateX(${shake}px) scale(${1.04 + 0.12 * progress})`, filter: done ? "brightness(0.3) blur(6px)" : "none" }}>
        {scene.media ? <Media key={index} scene={scene} fps={fps} /> : (
          <>
            <Stars drift={t} />
            <svg width="1080" height="1920" viewBox="0 0 1080 1920" style={{ position: "absolute" }}>
              <Visual t={t - scene.start} p={progress} />
            </svg>
          </>
        )}
      </AbsoluteFill>
      <AbsoluteFill style={{ background: "radial-gradient(ellipse at 50% 42%, transparent 45%, rgba(0,0,0,0.75) 100%)" }} />
      <AbsoluteFill style={{ background: "linear-gradient(to bottom, transparent 55%, rgba(0,0,0,0.7) 68%, transparent 88%)", transform: `translateY(${captionTop - CAPTION_TOP}px)` }} />
      <AbsoluteFill style={{ background: "white", opacity: flash }} />
      <div style={{ position: "absolute", top: 170, left: LEFT, width: WIDTH, textAlign: "center", color: GOLD, fontWeight: 800, fontSize: 32, letterSpacing: 4, textTransform: "uppercase", textShadow: "0 3px 12px black" }}>
        {series}
        <div style={{ color: "#c9cfe0", fontSize: 24, letterSpacing: 2, marginTop: 6, fontWeight: 700 }}>{credit}</div>
      </div>
      {hook && index === 0 && !done && (
        <div style={{ position: "absolute", top: 300, left: LEFT, width: WIDTH, display: "flex", justifyContent: "center" }}>
          <div style={{ background: GOLD, color: "#0a0b10", fontWeight: 800, fontSize: 66, lineHeight: 1.15, textAlign: "center", padding: "26px 34px", borderRadius: 18, textTransform: "uppercase", transform: "rotate(-1.5deg)" }}>
            {hook}
          </div>
        </div>
      )}
      {!done && <Captions words={scene.words} t={t} fps={fps} top={captionTop} />}
      {done && (
        <div style={{ position: "absolute", top: 620, left: LEFT, width: WIDTH, textAlign: "center", transform: `scale(${0.75 + 0.25 * card})` }}>
          {ending.map((line, i) => (
            <div key={i} style={{ color: i === 0 ? GOLD : "white", fontWeight: 800, fontSize: i === 0 ? 96 : 60, lineHeight: 1.2, marginBottom: 40, textTransform: "uppercase" }}>
              {line}
            </div>
          ))}
        </div>
      )}
    </AbsoluteFill>
  );
};
