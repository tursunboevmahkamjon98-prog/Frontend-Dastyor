/* A quiet winter landscape along the bottom of a light section: two layers
 * of snowy hills with small fir trees, in muted greens so it stays behind
 * the content. Drawn at a fixed aspect and sliced (not stretched) to the
 * section width, so the trees keep their shape. Pure decoration. */
const TREES: [x: number, base: number, h: number, back: boolean][] = [
  [60, 96, 54, true], [118, 100, 38, false], [260, 90, 46, true], [330, 98, 62, false],
  [372, 102, 36, false], [540, 92, 42, true], [690, 96, 50, false], [742, 100, 34, false],
  [905, 88, 48, true], [1010, 98, 58, false], [1062, 102, 36, false], [1200, 92, 44, true],
  [1300, 98, 56, false], [1385, 94, 40, true],
];

function fir(x: number, base: number, h: number) {
  const w = h * 0.62;
  const tiers = [0, 0.3, 0.56].map((t, i) => {
    const top = base - h + h * t;
    const bottom = base - h * (0.38 - i * 0.16) + h * 0.06 * i;
    const half = (w / 2) * (0.62 + i * 0.19);
    return `M${x},${top} L${x + half},${Math.min(bottom, base - 4)} L${x - half},${Math.min(bottom, base - 4)} Z`;
  });
  return tiers.join(" ");
}

export default function WinterForest({ className = "" }: { className?: string }) {
  return (
    <svg
      aria-hidden
      className={`pointer-events-none ${className}`}
      viewBox="0 0 1440 120"
      preserveAspectRatio="xMidYMax slice"
    >
      <path d="M0,86 C180,62 320,84 480,74 C660,62 800,88 980,72 C1150,58 1300,80 1440,70 L1440,120 L0,120 Z" fill="#e8eff5" />
      {TREES.filter((t) => t[3]).map(([x, base, h], i) => (
        <g key={`b${i}`}>
          <rect x={x - 2} y={base - 6} width="4" height="8" fill="#9aa9a0" />
          <path d={fir(x, base, h)} fill="#a9c2b4" />
        </g>
      ))}
      <path d="M0,104 C200,88 360,106 560,96 C760,86 900,108 1100,98 C1260,90 1360,100 1440,96 L1440,120 L0,120 Z" fill="#ffffff" />
      {TREES.filter((t) => !t[3]).map(([x, base, h], i) => (
        <g key={`f${i}`}>
          <rect x={x - 2.5} y={base - 6} width="5" height="9" fill="#7d8c83" />
          <path d={fir(x, base, h)} fill="#6f9c84" />
          <path d={`M${x},${base - h} l${h * 0.13},${h * 0.2} l-${h * 0.26},0 Z`} fill="#ffffff" opacity="0.9" />
        </g>
      ))}
    </svg>
  );
}
