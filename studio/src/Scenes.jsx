import { random } from "remotion";

// Procedural illustrations on a 1080x1920 canvas. The picture lives around y 450-1150.
// t: seconds since the scene began, p: scene progress 0..1.
const range = (n) => Array.from({ length: n }, (_, i) => i);
const clamp = (v) => Math.max(0, Math.min(1, v));

export const Stars = ({ drift }) => (
  <svg width="1080" height="1920" style={{ position: "absolute" }}>
    {range(220).map((i) => {
      const depth = 0.3 + random(`d${i}`);
      const y = (random(`y${i}`) * 1920 + drift * 14 * depth) % 1920;
      return <circle key={i} cx={random(`x${i}`) * 1080} cy={y} r={depth * 1.8} fill="white" opacity={0.25 + 0.6 * random(`o${i}`) * (0.7 + 0.3 * Math.sin(drift * 3 + i))} />;
    })}
  </svg>
);

const Glow = ({ id, color, cx, cy, r, opacity = 1 }) => (
  <>
    <radialGradient id={id}>
      <stop offset="0%" stopColor={color} stopOpacity="1" />
      <stop offset="100%" stopColor={color} stopOpacity="0" />
    </radialGradient>
    <circle cx={cx} cy={cy} r={r} fill={`url(#${id})`} opacity={opacity} />
  </>
);

// Head and shoulders, centred on x, head top at y.
const Bust = ({ x, y, s = 1, fill = "#05060a", rim = "none" }) => (
  <g transform={`translate(${x} ${y}) scale(${s})`} fill={fill} stroke={rim} strokeWidth={5 / s}>
    <path d="M0 0 C80 0 120 60 112 140 C106 205 70 250 52 262 L55 305 C150 330 250 370 275 520 L285 700 L-285 700 L-275 520 C-250 370 -150 330 -55 305 L-52 262 C-70 250 -106 205 -112 140 C-120 60 -80 0 0 0 Z" />
  </g>
);

// A warship shaped like a shark, nose to the right.
const Ship = ({ x, y, s = 1, fill = "#10131c", rim = "#7d8bb5", flame = "#ff7a3d" }) => (
  <g transform={`translate(${x} ${y}) scale(${s})`}>
    <ellipse cx="-190" cy="0" rx="90" ry="16" fill={flame} opacity="0.75" />
    <path d="M-150 -22 L-40 -34 L20 -95 L45 -34 L190 0 L40 28 L-10 70 L-30 28 L-150 22 Z" fill={fill} stroke={rim} strokeWidth="4" />
    <circle cx="105" cy="-6" r="7" fill="#ffd9a0" />
  </g>
);

const Club = ({ t }) => (
  <g>
    <Glow id="earth-glow" color="#4aa8ff" cx={720} cy={690} r={420} opacity={0.55} />
    <circle cx="720" cy="690" r="190" fill="#1d5fb8" />
    <path d="M600 600 q70 -60 150 -20 q-20 70 -90 60 q-30 60 -60 30 Z M760 740 q80 -20 110 20 q-30 90 -90 80 Z" fill="#3fae7a" opacity="0.8" />
    <circle cx="660" cy="640" r="195" fill="#05060a" opacity="0.45" />
    <path d="M0 1000 L150 905 L260 960 L390 880 L520 985 L700 915 L860 990 L1080 900 L1080 1920 L0 1920 Z" fill="#151a2b" />
    <path d="M70 430 H1010 M540 430 V1180 M70 430 V1180 M1010 430 V1180" stroke="#02030a" strokeWidth="26" fill="none" />
    <Bust x={330} y={700 + 4 * Math.sin(t)} s={1.15} rim="#4aa8ff" />
    <path d="M690 1040 h90 l-20 80 h-50 Z M735 1120 v70 M700 1190 h70" stroke="#bfe4ff" strokeWidth="6" fill="#4aa8ff33" />
  </g>
);

const War = ({ t }) => (
  <g>
    <Glow id="war-glow" color="#ff4a2a" cx={540} cy={1300} r={800} opacity={0.7} />
    <circle cx="540" cy="1560" r="620" fill="#16365f" stroke="#ff8a5a" strokeWidth="8" />
    {range(7).map((i) => (
      <Ship key={i} x={-250 + ((t * (130 + 40 * random(`ws${i}`)) + i * 230) % 1550)} y={500 + 90 * i * 0.85} s={0.45 + 0.4 * random(`wz${i}`)} />
    ))}
    {range(12).map((i) => {
      const on = Math.sin(t * 9 + i * 2.1) > 0.55;
      const x = random(`lx${i}`) * 1080;
      return on ? <path key={i} d={`M${x} ${480 + random(`ly${i}`) * 400} L${x + 140 - 280 * random(`lt${i}`)} 1180`} stroke="#ff5a3d" strokeWidth="7" opacity="0.85" /> : null;
    })}
    {range(5).map((i) => {
      const k = (t * 0.9 + i * 0.37) % 1;
      return <Glow key={i} id={`boom${i}`} color="#ffd24a" cx={150 + 190 * i} cy={980 + 50 * Math.sin(i * 4)} r={30 + 150 * k} opacity={1 - k} />;
    })}
  </g>
);

const Dunes = () => (
  <g>
    <path d="M0 1070 Q260 960 520 1060 T1080 1020 L1080 1920 L0 1920 Z" fill="#2a2233" />
    <path d="M0 1180 Q330 1080 640 1190 T1080 1150 L1080 1920 L0 1920 Z" fill="#17121f" />
  </g>
);

const Pyramid = () => (
  <g>
    <path d="M610 520 L1010 1080 L210 1080 Z" fill="#1b1a2b" stroke="#8a7ad0" strokeWidth="5" />
    <path d="M610 520 L1010 1080 L640 1080 Z" fill="#100f1d" />
    <path d="M560 1080 V975 Q610 925 660 975 V1080 Z" fill="#ffb347" />
  </g>
);

const Desert = ({ t, p }) => (
  <g>
    <Glow id="moon-glow" color="#c9d6ff" cx={240} cy={620} r={330} opacity={0.5} />
    <circle cx="240" cy="620" r="115" fill="#dfe6ff" />
    <Pyramid />
    <Dunes />
    <Ship x={-200 + 540 * clamp(p * 1.6)} y={900 + 220 * clamp(p * 1.6 - 0.5)} s={0.85} />
    {range(26).map((i) => <circle key={i} cx={(random(`sx${i}`) * 1080 + t * 160) % 1080} cy={1050 + random(`sy${i}`) * 160} r="3" fill="#d9b98a" opacity="0.5" />)}
  </g>
);

const Descend = ({ t, p }) => {
  const y = 330 + 420 * p;
  return (
    <g>
      <path d={`M540 ${y} L760 1100 L320 1100 Z`} fill="#ff5a3d" opacity={0.22 + 0.08 * Math.sin(t * 8)} />
      <Pyramid />
      <Dunes />
      <g transform={`rotate(90 540 ${y})`}><Ship x={540} y={y} s={1.5} rim="#ff7a5a" /></g>
      <Glow id="engine" color="#ff7a3d" cx={540} cy={y - 280} r={160} />
    </g>
  );
};

const Hall = ({ t, p }) => (
  <g>
    {range(6).map((i) => {
      const s = 1 - i * 0.14 + p * 0.05;
      return <rect key={i} x={540 - 520 * s} y={760 - 470 * s} width={1040 * s} height={900 * s} rx={60 * s} fill="none" stroke="#2f6d7a" strokeWidth={10 * s} opacity={0.9 - i * 0.1} />;
    })}
    {range(10).map((i) => {
      const left = i % 2 === 0;
      const x = left ? 60 + (i / 2) * 55 : 1020 - ((i - 1) / 2) * 55 - 60;
      const blink = 0.35 + 0.65 * Math.abs(Math.sin(t * 2.5 + i));
      return (
        <g key={i}>
          <rect x={x} y={720 + (i >> 1) * 35} width="60" height={420 - (i >> 1) * 55} fill="#0d1a22" stroke="#3aa7b5" strokeWidth="4" />
          <circle cx={x + 30} cy={760 + (i >> 1) * 35} r="11" fill="#6affe4" opacity={blink} />
        </g>
      );
    })}
    <Glow id="plan" color="#6affe4" cx={540} cy={690} r={300} opacity={0.35} />
    <g stroke="#9dfff0" strokeWidth="6" fill="none" strokeDasharray="1400" strokeDashoffset={1400 * (1 - clamp(p * 1.8))}>
      <circle cx="540" cy="660" r="95" />
      <path d="M410 640 Q540 460 670 640 M455 760 Q540 830 625 760 M540 830 V930 M430 930 H650 M670 640 h110 v-90" />
    </g>
  </g>
);

const Voice = ({ t }) => (
  <g>
    <Glow id="alarm" color="#ff2d3d" cx={540} cy={720} r={650} opacity={0.35 + 0.3 * Math.abs(Math.sin(t * 4))} />
    {[-1, 0, 1].map((i) => <Bust key={i} x={540 + i * 300} y={600 + Math.abs(i) * 90} s={0.75 - Math.abs(i) * 0.1} rim="#ff4a55" />)}
    {range(41).map((i) => {
      const h = 14 + 150 * Math.abs(Math.sin(t * 11 + i * 0.7) * random(`v${i}`));
      return <rect key={i} x={80 + i * 22.5} y={1060 - h / 2} width="12" height={h} rx="6" fill="#ff6a74" />;
    })}
  </g>
);

const bolt = (i, t) => {
  const seed = Math.floor(t * 14);
  const a = (i / 7) * Math.PI * 2 + random(`a${i}-${seed}`);
  let d = `M${540 + 200 * Math.cos(a)} ${720 + 220 * Math.sin(a)}`;
  for (let k = 1; k <= 5; k++) {
    const r = 200 + k * 62;
    const j = a + (random(`j${i}-${k}-${seed}`) - 0.5) * 0.55;
    d += ` L${540 + r * Math.cos(j)} ${720 + r * Math.sin(j)}`;
  }
  return d;
};

const Helmet = ({ t, p }) => (
  <g>
    <Glow id="helm" color="#7ad7ff" cx={540} cy={720} r={520} opacity={0.35 + 0.5 * p} />
    <Bust x={540} y={600} s={1.1} rim="#7ad7ff" />
    <path d="M340 800 C320 520 440 450 540 450 C640 450 760 520 740 800 Z" fill="#bfeaff22" stroke="#d9f4ff" strokeWidth="8" />
    <path d="M400 560 Q460 490 540 485" stroke="white" strokeWidth="10" fill="none" opacity="0.7" />
    {p > 0.35 && range(7).map((i) => <path key={i} d={bolt(i, t)} stroke="#eaffff" strokeWidth="6" fill="none" opacity={0.9 * clamp((p - 0.35) * 2)} />)}
    <circle cx="790" cy="860" r="48" fill="#0d1a22" stroke="#d9f4ff" strokeWidth="6" />
    <path d="M790 860 L790 822" stroke="#ffd24a" strokeWidth="9" transform={`rotate(${-90 + 220 * clamp(p * 1.4)} 790 860)`} />
  </g>
);

const Eye = ({ x, y, open, color, s = 1 }) => (
  <g transform={`translate(${x} ${y}) scale(${s})`}>
    <path d={`M-190 0 Q0 ${-150 * open} 190 0 Q0 ${130 * open} -190 0 Z`} fill="#0b0d16" stroke="#e8ecff" strokeWidth="7" />
    {open > 0.15 && (
      <>
        <Glow id={`iris-${x}`} color={color} cx={0} cy={0} r={150 * open} />
        <ellipse rx="44" ry={52 * open} fill={color} />
        <ellipse rx="12" ry={40 * open} fill="#05060a" />
      </>
    )}
  </g>
);

const Eyes = ({ p }) => {
  const open = clamp((p - 0.3) * 3);
  return (
    <g>
      <Glow id="wake" color="#ffb000" cx={540} cy={750} r={700} opacity={0.45 * open} />
      <Eye x={315} y={740} open={open} color="#ffb000" />
      <Eye x={765} y={740} open={open} color="#ffb000" />
    </g>
  );
};

const Ancient = ({ t, p }) => (
  <g>
    <Glow id="king" color="#ffb000" cx={540} cy={720} r={620} opacity={0.6} />
    {range(24).map((i) => <path key={i} d="M540 720 L520 80 L560 80 Z" fill="#ffd24a" opacity="0.14" transform={`rotate(${i * 15 + t * 8} 540 720)`} />)}
    <Bust x={540} y={590 - 60 * p} s={1.2 + 0.1 * p} rim="#ffd24a" />
    <path d="M410 600 L440 490 L490 560 L540 450 L590 560 L640 490 L670 600" stroke="#ffd24a" strokeWidth="10" fill="none" transform={`translate(0 ${-60 * p})`} />
    <circle cx="495" cy={730 - 66 * p} r="12" fill="#ffd24a" />
    <circle cx="585" cy={730 - 66 * p} r="12" fill="#ffd24a" />
  </g>
);

const Split = ({ t, p }) => (
  <g>
    <Glow id="cold" color="#3f8cff" cx={230} cy={730} r={520} opacity={0.55} />
    <Glow id="warm" color="#ffb000" cx={850} cy={730} r={520} opacity={0.4 + 0.3 * Math.sin(t * 3)} />
    <clipPath id="left-half"><rect x="0" y="0" width="540" height="1920" /></clipPath>
    <clipPath id="right-half"><rect x="540" y="0" width="540" height="1920" /></clipPath>
    <g clipPath="url(#left-half)"><Bust x={540} y={590} s={1.35} fill="#0b1a35" rim="#3f8cff" /></g>
    <g clipPath="url(#right-half)"><Bust x={540} y={590} s={1.35} fill="#33200a" rim="#ffb000" /></g>
    <path d="M540 570 L515 660 L565 750 L520 860 L560 970 L540 1180" stroke="white" strokeWidth={4 + 6 * p} fill="none" />
    <circle cx="475" cy="765" r="14" fill="#8fc0ff" />
    <circle cx="605" cy="765" r="14" fill="#ffd24a" />
  </g>
);

const Hidden = ({ t, p }) => (
  <g>
    <Glow id="mind" color="#ffb000" cx={720} cy={650} r={380} opacity={0.3 + 0.5 * p} />
    <path d="M540 470 C360 470 270 590 290 720 C240 800 300 940 420 930 C450 1010 540 1000 540 940 Z" fill="#12294f" stroke="#6aa8ff" strokeWidth="7" />
    <path d="M540 470 C720 470 810 590 790 720 C840 800 780 940 660 930 C630 1010 540 1000 540 940 Z" fill="#120d08" stroke="#ffb000" strokeWidth="7" />
    {range(14).map((i) => {
      const x = 575 + random(`hx${i}`) * 180;
      const y = 560 + random(`hy${i}`) * 320;
      return <circle key={i} cx={x} cy={y} r={5 + 9 * Math.abs(Math.sin(t * 3 + i))} fill="#ffd24a" opacity={clamp(p * 2 - random(`ho${i}`))} />;
    })}
    <path d="M360 640 q80 -40 140 20 M340 760 q90 30 170 -10 M390 870 q60 -30 120 10" stroke="#6aa8ff" strokeWidth="6" fill="none" />
  </g>
);

const Detector = ({ t, p }) => {
  const calm = clamp((p - 0.45) * 3);
  const needle = (1 - calm) * 48 * Math.sin(t * 13) - 5 * calm;
  return (
    <g>
      <Glow id="hair" color="#ff6a2a" cx={780} cy={640} r={330} opacity={0.5} />
      <path d="M800 475 C690 475 665 580 665 670 C665 760 630 810 605 850 C690 880 760 850 800 800 C840 850 920 885 995 850 C960 810 935 760 935 670 C935 580 910 475 800 475 Z" fill="#c94318" />
      <Bust x={800} y={520} s={0.8} rim="#ff7a3d" />
      <path d="M710 610 C720 500 860 480 892 600 C830 590 770 560 760 535 C750 575 730 600 710 610 Z" fill="#e0561f" />
      <g transform="translate(-70 60)">
      <rect x="130" y="700" width="560" height="430" rx="30" fill="#141a28" stroke="#8b97b8" strokeWidth="6" />
      <path d="M200 990 A210 210 0 0 1 620 990" stroke="#e8ecff" strokeWidth="8" fill="none" />
      <path d="M560 862 A210 210 0 0 1 620 990" stroke="#ff4a55" strokeWidth="16" fill="none" />
      <path d="M410 990 L410 805" stroke="#ffd24a" strokeWidth="10" transform={`rotate(${needle} 410 990)`} />
      <circle cx="410" cy="990" r="22" fill="#ffd24a" />
      <circle cx="590" cy="1070" r="22" fill={calm > 0.6 ? "#4dff9a" : "#ff4a55"} />
      </g>
    </g>
  );
};

const Sleep = ({ p }) => {
  const open = clamp((p - 0.45) * 4);
  return (
    <g>
      <Glow id="night" color="#2a4a9a" cx={540} cy={700} r={650} opacity={0.5} />
      <Glow id="sly" color="#ffb000" cx={765} cy={740} r={380} opacity={0.5 * open} />
      <Eye x={315} y={740} open={0.02} color="#3f8cff" />
      <Eye x={765} y={740} open={open} color="#ffb000" />
      {[0, 1, 2].map((i) => <text key={i} x={170 + i * 75} y={590 - i * 65} fill="#a9c4ff" fontSize={50 + i * 18} fontWeight="800" opacity={1 - open}>z</text>)}
    </g>
  );
};

const Fleet = ({ t, p }) => (
  <g>
    <Glow id="dwarf" color="#ff5a2a" cx={830} cy={560} r={360} opacity={0.75} />
    <circle cx="830" cy="560" r="105" fill="#ff7a3d" />
    {range(16).map((i) => {
      const depth = random(`fz${i}`);
      return <Ship key={i} x={((random(`fx${i}`) * 1300 + t * (25 + 50 * depth)) % 1350) - 150} y={470 + random(`fy${i}`) * 680} s={0.28 + 0.55 * depth + 0.1 * p} />;
    })}
  </g>
);

const Lever = ({ t, p }) => {
  // The hand reaches for the lever and freezes just short of it.
  const reach = clamp(p * 1.9);
  const frozen = reach >= 1;
  const tremble = frozen ? 7 * Math.sin(t * 42) : 0;
  return (
    <g>
      <Glow id="danger" color={frozen ? "#ffb000" : "#3f8cff"} cx={700} cy={720} r={560} opacity={0.55} />
      <rect x="620" y="620" width="330" height="520" rx="26" fill="#161c2c" stroke="#8b97b8" strokeWidth="7" />
      <rect x="765" y="700" width="40" height="300" rx="20" fill="#05060a" />
      <path d="M785 920 L690 640" stroke="#c9cfe0" strokeWidth="34" strokeLinecap="round" />
      <circle cx="690" cy="640" r="58" fill="#ff3d4a" />
      <g transform={`translate(${-520 + 520 * reach + tremble} ${160 - 150 * reach})`}>
        <path d="M-120 900 L200 720 C260 690 290 640 360 610 L520 540 C560 525 575 570 540 590 L440 645 L545 625 C590 620 592 668 550 678 L450 700 L530 705 C570 712 562 755 525 755 L420 760 L480 775 C515 788 495 825 460 818 L330 800 C260 850 150 880 40 960 Z" fill="#c98f6b" stroke="#2a150d" strokeWidth="7" />
      </g>
    </g>
  );
};

export const SCENES = {
  club: Club, war: War, desert: Desert, descend: Descend, hall: Hall, voice: Voice, helmet: Helmet, eyes: Eyes,
  ancient: Ancient, split: Split, hidden: Hidden, detector: Detector, sleep: Sleep, fleet: Fleet, lever: Lever,
};
