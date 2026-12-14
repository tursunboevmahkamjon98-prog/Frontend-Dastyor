/* Accumulated snow for a header/footer/section edge — one continuous,
 * smoothly undulating mass (a single bezier curve, not a row of circles —
 * overlapping circles read as a mechanical scalloped trim at this scale).
 * Spans the full width as one piece, never a repeating tile. Optionally
 * grows a handful of icicles hanging from the ridge's local underside at
 * irregular x-positions, lengths and widths — real eaves ice forms in
 * uneven clusters with gaps, never an evenly-spaced row. Pure decoration:
 * aria-hidden, pointer-events-none, absolutely positioned by the caller so
 * it never affects real layout. `preserveAspectRatio="none"` stretches the
 * artwork to the parent's width. */
const W = 1200;
const RIDGE_H = 72;

/* Depth of the wave's lower edge at each x — irregular on purpose (ranges
 * 12 to 72, no repeating period) so the mass reads as one organic drift
 * rather than a tiled pattern. */
const WAVE_POINTS: [x: number, depth: number][] = [
  [0, 18], [80, 55], [160, 25], [240, 68], [320, 15], [400, 60],
  [480, 30], [560, 72], [640, 20], [720, 50], [800, 35], [880, 65],
  [960, 12], [1040, 58], [1120, 28], [1200, 45],
];

function ridgePath() {
  let d = `M0,${WAVE_POINTS[0][1]} `;
  for (let i = 0; i < WAVE_POINTS.length - 1; i++) {
    const [x0, y0] = WAVE_POINTS[i];
    const [x1, y1] = WAVE_POINTS[i + 1];
    const dx = (x1 - x0) * 0.4;
    d += `C${x0 + dx},${y0} ${x1 - dx},${y1} ${x1},${y1} `;
  }
  d += `L${W},0 L0,0 Z`;
  return d;
}

type IcicleSpec = { cx: number; baseY: number; width: number; length: number };

/* Each one anchored at the wave's own local depth at that x (see
 * WAVE_POINTS above), so it reads as hanging from the snow rather than
 * floating at an arbitrary height. Sparse and irregular — real icicles
 * form in uneven clusters with gaps, never an evenly-spaced row. */
const ICICLE_SPECS: IcicleSpec[] = [
  { cx: 240, baseY: 68, width: 11, length: 38 },
  { cx: 400, baseY: 60, width: 15, length: 58 },
  { cx: 640, baseY: 20, width: 9, length: 26 },
  { cx: 880, baseY: 65, width: 13, length: 46 },
  { cx: 1120, baseY: 28, width: 10, length: 34 },
];

/* A tapering, slightly asymmetric icicle (real ones aren't perfect cones):
 * bulges a little on one side on the way down, narrows unevenly, ends in a
 * fine point rather than a rounded drip tip. */
function icicleBody({ cx, baseY, width, length }: IcicleSpec) {
  const left = cx - width / 2;
  const right = cx + width / 2;
  const tipY = baseY + length;
  const y1 = baseY + length * 0.25;
  const y2 = baseY + length * 0.55;
  const y3 = baseY + length * 0.8;
  const bow = width * 0.2;
  return (
    `M${left},${baseY} ` +
    `C${left - bow * 0.3},${y1} ${cx - bow},${y2} ${cx - bow * 0.5},${y3} ` +
    `C${cx - bow * 0.2},${baseY + length * 0.9} ${cx - 1},${tipY - length * 0.04} ${cx},${tipY} ` +
    `Q${cx + bow * 0.6},${y3} ${cx + bow},${y2} ` +
    `C${cx + bow * 1.3},${y1} ${right + bow * 0.2},${baseY + length * 0.08} ${right},${baseY} Z`
  );
}
function icicleHighlight({ cx, baseY, width, length }: IcicleSpec) {
  const x = cx - width * 0.22;
  return `M${x},${baseY + length * 0.1} C${x - 1},${baseY + length * 0.35} ${x + 1},${baseY + length * 0.6} ${cx - 1},${baseY + length * 0.8}`;
}
function icicleShadow({ cx, baseY, width, length }: IcicleSpec) {
  const x = cx + width * 0.26;
  return `M${x},${baseY + length * 0.14} C${x + 1},${baseY + length * 0.4} ${x - 1},${baseY + length * 0.62} ${cx + 1},${baseY + length * 0.82}`;
}

export default function SnowEdge({
  className = "",
  icicles = false,
  /** Bulge upward from a bottom baseline instead of hanging down from a
   * top one — for an edge where the snow should read as piled ON TOP
   * (e.g. a footer's top edge, or a section's lower boundary) rather than
   * hanging below (a header/nav bar). Icicles always hang down regardless
   * (gravity doesn't flip), so this is only meant for the snow-only case. */
  flip = false,
}: {
  className?: string;
  icicles?: boolean;
  flip?: boolean;
}) {
  const h = icicles ? RIDGE_H + 60 : RIDGE_H;

  return (
    <svg
      aria-hidden
      className={className}
      viewBox={`0 0 ${W} ${h}`}
      preserveAspectRatio="none"
      style={{
        transform: flip ? "scaleY(-1)" : undefined,
        filter: "drop-shadow(0 3px 3px rgba(15, 23, 42, 0.18))",
      }}
    >
      <defs>
        {/* Opaque where it meets the snow, fading toward the tip — a thin
            icicle lets more light through than a thick one. */}
        <linearGradient id="winter-ice-fade" x1="0" y1="0" x2="0" y2="1">
          <stop offset="0%" stopColor="#eaf6fb" stopOpacity="0.95" />
          <stop offset="55%" stopColor="#dff1fb" stopOpacity="0.72" />
          <stop offset="100%" stopColor="#cfe8f5" stopOpacity="0.22" />
        </linearGradient>
      </defs>

      <path d={ridgePath()} fill="#ffffff" />

      {icicles &&
        ICICLE_SPECS.map((spec, i) => (
          <g key={i}>
            <path d={icicleBody(spec)} fill="url(#winter-ice-fade)" />
            <path d={icicleHighlight(spec)} stroke="#ffffff" strokeWidth="1" strokeLinecap="round" fill="none" opacity="0.85" />
            <path d={icicleShadow(spec)} stroke="#8fb3c9" strokeWidth="0.8" strokeLinecap="round" fill="none" opacity="0.4" />
          </g>
        ))}
    </svg>
  );
}
