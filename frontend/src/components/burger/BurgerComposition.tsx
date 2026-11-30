/**
 * BurgerComposition
 * Each ingredient is a separate div (.burger-layer) so GSAP can animate
 * each one independently via class selectors: .b-top-bun, .b-sauce, etc.
 *
 * Assembly baseline (all y:0): layers stack tightly from bottom to top.
 * GSAP separation adds extra y offsets.
 */
export default function BurgerComposition() {
  return (
    <div
      className="burger-composition relative select-none"
      style={{ width: 260, height: 220 }}
      aria-label="Burger illustration"
      role="img"
    >
      {/* ── Layers stacked bottom → top via absolute positioning ── */}

      {/* Bottom bun */}
      <div className="burger-layer b-bot-bun absolute left-1/2 -translate-x-1/2" style={{ bottom: 0 }}>
        <BottomBun />
      </div>

      {/* Patty 2 */}
      <div className="burger-layer b-patty2 absolute left-1/2 -translate-x-1/2" style={{ bottom: 28 }}>
        <Patty label="Second smashed beef patty" />
      </div>

      {/* Patty 1 */}
      <div className="burger-layer b-patty1 absolute left-1/2 -translate-x-1/2" style={{ bottom: 50 }}>
        <Patty label="First smashed beef patty" />
      </div>

      {/* Cheese */}
      <div className="burger-layer b-cheese absolute left-1/2 -translate-x-1/2" style={{ bottom: 68 }}>
        <Cheese />
      </div>

      {/* Onions */}
      <div className="burger-layer b-onions absolute left-1/2 -translate-x-1/2" style={{ bottom: 80 }}>
        <Onions />
      </div>

      {/* Pickles */}
      <div className="burger-layer b-pickles absolute left-1/2 -translate-x-1/2" style={{ bottom: 88 }}>
        <Pickles />
      </div>

      {/* Tomato */}
      <div className="burger-layer b-tomato absolute left-1/2 -translate-x-1/2" style={{ bottom: 96 }}>
        <Tomato />
      </div>

      {/* Lettuce */}
      <div className="burger-layer b-lettuce absolute left-1/2 -translate-x-1/2" style={{ bottom: 104 }}>
        <Lettuce />
      </div>

      {/* Sauce */}
      <div className="burger-layer b-sauce absolute left-1/2 -translate-x-1/2" style={{ bottom: 118 }}>
        <Sauce />
      </div>

      {/* Top bun */}
      <div className="burger-layer b-top-bun absolute left-1/2 -translate-x-1/2" style={{ bottom: 128 }}>
        <TopBun />
      </div>

      {/* Soft shadow under burger */}
      <div
        className="absolute left-1/2 -translate-x-1/2 bottom-0"
        style={{
          width: 220,
          height: 20,
          background: 'radial-gradient(ellipse, rgba(0,0,0,0.3) 0%, transparent 70%)',
          filter: 'blur(4px)',
        }}
        aria-hidden="true"
      />
    </div>
  );
}

/* ──────────────────────────────────────────────────────────────────
   Individual ingredient SVG components
   Each is sized to feel like a cross-section of a premium burger.
─────────────────────────────────────────────────────────────────── */

function TopBun() {
  return (
    <svg width="200" height="90" viewBox="0 0 200 90" fill="none" xmlns="http://www.w3.org/2000/svg"
         aria-hidden="true">
      <defs>
        <radialGradient id="bunTopGrad" cx="45%" cy="35%" r="60%">
          <stop offset="0%"   stopColor="#E09830" />
          <stop offset="60%"  stopColor="#C07820" />
          <stop offset="100%" stopColor="#8A5210" />
        </radialGradient>
        <radialGradient id="bunTopGlow" cx="50%" cy="30%" r="50%">
          <stop offset="0%"   stopColor="#F0B840" stopOpacity="0.4" />
          <stop offset="100%" stopColor="#C07820" stopOpacity="0" />
        </radialGradient>
      </defs>
      {/* Dome */}
      <ellipse cx="100" cy="55" rx="96" ry="30" fill="#8A5210" opacity="0.5" />
      <path
        d="M6 60 C6 28, 194 28, 194 60 L194 72 C194 78, 6 78, 6 72 Z"
        fill="url(#bunTopGrad)"
      />
      <path
        d="M6 60 C6 28, 194 28, 194 60"
        fill="url(#bunTopGlow)"
      />
      {/* Bottom edge highlight */}
      <rect x="6" y="68" width="188" height="10" rx="5" fill="#C07820" />
      {/* Sesame seeds */}
      {[[80,38],[110,32],[140,38],[65,46],[96,52],[125,48],[155,42]].map(([x,y], i) => (
        <ellipse key={i} cx={x} cy={y} rx="5" ry="3"
                 fill="#F5F0DF" opacity="0.75"
                 transform={`rotate(${i * 25}, ${x}, ${y})`} />
      ))}
    </svg>
  );
}

function Sauce() {
  return (
    <svg width="180" height="14" viewBox="0 0 180 14" fill="none" xmlns="http://www.w3.org/2000/svg"
         aria-hidden="true">
      <path
        d="M4 7 Q20 2, 40 8 Q60 14, 80 7 Q100 0, 120 7 Q140 14, 160 7 Q170 4, 176 7"
        stroke="#E8D8A8" strokeWidth="10" strokeLinecap="round" fill="none" opacity="0.9"
      />
    </svg>
  );
}

function Lettuce() {
  return (
    <svg width="220" height="22" viewBox="0 0 220 22" fill="none" xmlns="http://www.w3.org/2000/svg"
         aria-hidden="true">
      <defs>
        <linearGradient id="lettuceGrad" x1="0" y1="0" x2="0" y2="1">
          <stop offset="0%"   stopColor="#6B9A3A" />
          <stop offset="100%" stopColor="#4A7028" />
        </linearGradient>
      </defs>
      {/* Wavy lettuce edge */}
      <path
        d="M2 16 Q14 2, 28 10 Q42 18, 56 6 Q70 -4, 84 10 Q98 20, 112 8 Q126 -2, 140 10 Q154 20, 168 8 Q182 -2, 196 10 Q210 20, 218 14 L218 22 L2 22 Z"
        fill="url(#lettuceGrad)"
      />
      {/* Vein lines */}
      <line x1="40" y1="10" x2="40" y2="22" stroke="#3D5F20" strokeWidth="1" opacity="0.4" />
      <line x1="80" y1="8"  x2="80" y2="22" stroke="#3D5F20" strokeWidth="1" opacity="0.4" />
      <line x1="120" y1="8" x2="120" y2="22" stroke="#3D5F20" strokeWidth="1" opacity="0.4" />
      <line x1="160" y1="8" x2="160" y2="22" stroke="#3D5F20" strokeWidth="1" opacity="0.4" />
    </svg>
  );
}

function Tomato() {
  return (
    <svg width="190" height="14" viewBox="0 0 190 14" fill="none" xmlns="http://www.w3.org/2000/svg"
         aria-hidden="true">
      <defs>
        <radialGradient id="tomGrad" cx="50%" cy="40%" r="60%">
          <stop offset="0%"   stopColor="#E05030" />
          <stop offset="100%" stopColor="#B03020" />
        </radialGradient>
      </defs>
      {/* Two overlapping tomato slices */}
      <ellipse cx="68"  cy="7" rx="66" ry="6" fill="url(#tomGrad)" opacity="0.92" />
      <ellipse cx="124" cy="7" rx="62" ry="6" fill="url(#tomGrad)" opacity="0.92" />
      {/* Seed lines */}
      <line x1="68" y1="3" x2="68" y2="11" stroke="#C04020" strokeWidth="1" opacity="0.4" />
      <line x1="124" y1="3" x2="124" y2="11" stroke="#C04020" strokeWidth="1" opacity="0.4" />
    </svg>
  );
}

function Pickles() {
  return (
    <svg width="170" height="12" viewBox="0 0 170 12" fill="none" xmlns="http://www.w3.org/2000/svg"
         aria-hidden="true">
      <defs>
        <linearGradient id="pickleGrad" x1="0" y1="0" x2="0" y2="1">
          <stop offset="0%"   stopColor="#8AAA30" />
          <stop offset="100%" stopColor="#5A7820" />
        </linearGradient>
      </defs>
      {[20, 60, 100, 140].map((cx, i) => (
        <g key={i}>
          <ellipse cx={cx} cy="6" rx="22" ry="5" fill="url(#pickleGrad)" />
          {/* Pickle texture lines */}
          <line x1={cx-10} y1="6" x2={cx+10} y2="6" stroke="#4A6818" strokeWidth="1" opacity="0.5" />
          <line x1={cx-5}  y1="2" x2={cx-5}  y2="10" stroke="#4A6818" strokeWidth="0.5" opacity="0.4" />
          <line x1={cx+5}  y1="2" x2={cx+5}  y2="10" stroke="#4A6818" strokeWidth="0.5" opacity="0.4" />
        </g>
      ))}
    </svg>
  );
}

function Onions() {
  return (
    <svg width="185" height="10" viewBox="0 0 185 10" fill="none" xmlns="http://www.w3.org/2000/svg"
         aria-hidden="true">
      {[30, 70, 110, 150].map((cx, i) => (
        <ellipse key={i} cx={cx} cy="5" rx="30" ry="4"
                 fill="none" stroke="#D4A030" strokeWidth="2.5"
                 opacity="0.65" />
      ))}
    </svg>
  );
}

function Cheese() {
  return (
    <svg width="210" height="22" viewBox="0 0 210 22" fill="none" xmlns="http://www.w3.org/2000/svg"
         aria-hidden="true">
      <defs>
        <linearGradient id="cheeseGrad" x1="0" y1="0" x2="0" y2="1">
          <stop offset="0%"   stopColor="#F0C840" />
          <stop offset="100%" stopColor="#D4A020" />
        </linearGradient>
      </defs>
      {/* Cheese with melted drips */}
      <rect x="6" y="4" width="198" height="12" rx="2" fill="url(#cheeseGrad)" />
      {/* Melted drips */}
      {[30, 70, 110, 150, 185].map((x, i) => (
        <path key={i}
          d={`M${x} 16 Q${x+4} 20, ${x} 22 Q${x-4} 20, ${x} 16`}
          fill="#D4A020"
        />
      ))}
      {/* Shine */}
      <rect x="20" y="6" width="80" height="4" rx="2" fill="#FFF0A0" opacity="0.4" />
    </svg>
  );
}

function Patty({ label }: { label: string }) {
  return (
    <svg width="190" height="28" viewBox="0 0 190 28" fill="none" xmlns="http://www.w3.org/2000/svg"
         aria-label={label}>
      <defs>
        <radialGradient id="pattyGrad" cx="40%" cy="30%" r="70%">
          <stop offset="0%"   stopColor="#4A2810" />
          <stop offset="100%" stopColor="#1E0C04" />
        </radialGradient>
      </defs>
      {/* Patty body */}
      <ellipse cx="95" cy="14" rx="92" ry="12" fill="url(#pattyGrad)" />
      {/* Grill marks */}
      {[30, 60, 90, 120, 155].map((x, i) => (
        <line key={i}
          x1={x} y1="6" x2={x + 20} y2="22"
          stroke="#0A0402" strokeWidth="3" opacity="0.5"
          strokeLinecap="round"
        />
      ))}
      {/* Edge highlight */}
      <ellipse cx="95" cy="10" rx="80" ry="5" fill="#6A3818" opacity="0.3" />
    </svg>
  );
}

function BottomBun() {
  return (
    <svg width="210" height="34" viewBox="0 0 210 34" fill="none" xmlns="http://www.w3.org/2000/svg"
         aria-hidden="true">
      <defs>
        <linearGradient id="botBunGrad" x1="0" y1="0" x2="0" y2="1">
          <stop offset="0%"   stopColor="#D09030" />
          <stop offset="100%" stopColor="#9A6818" />
        </linearGradient>
      </defs>
      {/* Top surface */}
      <rect x="4" y="4" width="202" height="20" rx="4" fill="url(#botBunGrad)" />
      {/* Bottom curved edge */}
      <path
        d="M4 20 L4 26 Q105 38, 206 26 L206 20 Z"
        fill="#8A5A14"
      />
      {/* Top shine */}
      <rect x="20" y="6" width="100" height="6" rx="3" fill="#E8B040" opacity="0.3" />
    </svg>
  );
}
