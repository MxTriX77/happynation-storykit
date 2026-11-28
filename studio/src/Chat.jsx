import {
  AbsoluteFill, Audio, interpolate, spring, staticFile,
  useCurrentFrame, useVideoConfig,
} from "remotion";
import { useFonts } from "./fonts";

// Safe zones: nothing readable in the top 150 px, right 130 px, bottom 400 px.
const LEFT = 60;
const WIDTH = 880;
const FONT = "Montserrat, sans-serif";

const Bubble = ({ line, label, frame, fps, instant }) => {
  const you = line.who === "you";
  const enter = instant ? 1 : spring({ frame: frame - line.start * fps, fps, config: { damping: 14, mass: 0.5 } });
  return (
    <div style={{
      alignSelf: you ? "flex-end" : "flex-start", maxWidth: 760, flexShrink: 0,
      opacity: Math.min(1, enter * 1.5), transformOrigin: you ? "100% 100%" : "0% 100%",
      transform: `translateY(${(1 - enter) * 40}px) scale(${0.85 + 0.15 * enter})`,
    }}>
      <div style={{ color: you ? "#ff7ab0" : "#5ef2c4", fontWeight: 800, fontSize: 30, margin: "0 18px 8px", textAlign: you ? "right" : "left" }}>
        {label}
      </div>
      <div style={{
        background: you ? "linear-gradient(135deg, #ff3d81, #a13dff)" : "#232733",
        border: you ? "none" : "3px solid #5ef2c4",
        color: "white", fontWeight: 700, fontSize: 56, lineHeight: 1.25, padding: "26px 36px",
        borderRadius: 44, [you ? "borderBottomRightRadius" : "borderBottomLeftRadius"]: 12,
      }}>
        {line.text}
      </div>
    </div>
  );
};

const Typing = ({ frame }) => (
  <div style={{ alignSelf: "flex-start", display: "flex", gap: 16, background: "#232733", borderRadius: 40, padding: "34px 40px", flexShrink: 0 }}>
    {[0, 1, 2].map((i) => (
      <div key={i} style={{ width: 22, height: 22, borderRadius: 11, background: "#5ef2c4", transform: `translateY(${-10 * Math.max(0, Math.sin(frame / 2.2 - i))}px)` }} />
    ))}
  </div>
);

export const Chat = ({ title, ending, lines, labels, endingStart }) => {
  useFonts();
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const t = frame / fps;
  const shown = lines.filter((l) => t >= l.start);
  const typing = lines.some((l) => l.typing !== null && t >= l.typing && t < l.start);
  const last = shown[shown.length - 1];
  const zoom = last?.punch && !typing
    ? interpolate(frame - last.start * fps, [0, 8], [1, 1.04], { extrapolateLeft: "clamp", extrapolateRight: "clamp" })
    : 1;
  const done = t >= endingStart;
  const pulse = spring({ frame: frame - endingStart * fps, fps, config: { damping: 12 } });

  return (
    <AbsoluteFill style={{ background: `radial-gradient(circle at ${50 + 25 * Math.sin(t / 3)}% 30%, #2a1a4a, #0b0c12 70%)`, fontFamily: FONT }}>
      <Audio src={staticFile("audio.wav")} />
      <div style={{ position: "absolute", top: 180, left: LEFT, width: WIDTH, display: "flex", justifyContent: "center" }}>
        <div style={{ background: "white", color: "#111", fontWeight: 800, fontSize: 52, lineHeight: 1.25, textAlign: "center", padding: "24px 32px", borderRadius: 24 }}>
          {title}
        </div>
      </div>
      <div style={{
        position: "absolute", top: 470, left: LEFT, width: WIDTH, height: 950,
        display: "flex", flexDirection: "column", justifyContent: "flex-end", overflow: "hidden",
        WebkitMaskImage: "linear-gradient(to bottom, transparent, black 140px)",
        // Side padding leaves room for the punchline zoom, so bubbles are not clipped.
        padding: "0 24px", boxSizing: "border-box",
        opacity: done ? 0 : 1,
      }}>
        <div style={{ display: "flex", flexDirection: "column", gap: 30, flexShrink: 0, transform: `scale(${zoom})`, transformOrigin: "50% 100%" }}>
          {shown.map((line, i) => (
            <Bubble key={i} line={line} label={labels[line.who]} frame={frame} fps={fps} instant={i === 0} />
          ))}
          {typing && <Typing frame={frame} />}
        </div>
      </div>
      {done && (
        <div style={{ position: "absolute", top: 700, left: LEFT, width: WIDTH, textAlign: "center", color: "white", fontWeight: 800, fontSize: 86, lineHeight: 1.2, transform: `scale(${0.8 + 0.2 * pulse})` }}>
          {ending}
          <div style={{ fontSize: 100, color: "#5ef2c4", marginTop: 30 }}>↓</div>
        </div>
      )}
    </AbsoluteFill>
  );
};
