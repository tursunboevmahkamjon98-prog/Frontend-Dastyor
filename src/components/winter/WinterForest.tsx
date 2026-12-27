/* A quiet winter landscape along the bottom of a light section: two layers
 * of snowy hills with small snowy 3D firs, the far ones paler, behind
 * the content. Drawn at a fixed aspect and sliced (not stretched) to the
 * section width, so the trees keep their shape. Pure decoration. */
const TREES: [x: number, base: number, h: number, back: boolean][] = [
  [60, 96, 54, true], [118, 100, 38, false], [260, 90, 46, true], [330, 98, 62, false],
  [372, 102, 36, false], [540, 92, 42, true], [690, 96, 50, false], [742, 100, 34, false],
  [905, 88, 48, true], [1010, 98, 58, false], [1062, 102, 36, false], [1200, 92, 44, true],
  [1300, 98, 56, false], [1385, 94, 40, true],
];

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
        <image key={`b${i}`} href="/art3d/ny/qoragay.webp" x={x - h * 0.39} y={base + 5 - h} width={h * 0.78} height={h} opacity="0.5" />
      ))}
      <path d="M0,104 C200,88 360,106 560,96 C760,86 900,108 1100,98 C1260,90 1360,100 1440,96 L1440,120 L0,120 Z" fill="#ffffff" />
      {TREES.filter((t) => !t[3]).map(([x, base, h], i) => (
        <image key={`f${i}`} href="/art3d/ny/qoragay.webp" x={x - h * 0.39} y={base + 5 - h} width={h * 0.78} height={h} />
      ))}
    </svg>
  );
}
