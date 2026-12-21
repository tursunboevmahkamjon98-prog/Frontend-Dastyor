/* Large geometric ice crystals behind a section, turning very slowly, in a
 * pale icy blue: a "frosted window" feel that differs from the falling
 * snow. Pure decoration, absolutely positioned inside a relative section. */
const FLAKES = [
  { left: "-2%", top: "8%", size: 180, duration: 90, op: 0.5 },
  { left: "86%", top: "-4%", size: 150, duration: 110, op: 0.45 },
  { left: "44%", top: "62%", size: 110, duration: 80, op: 0.35 },
] as const;

function Crystal({ size }: { size: number }) {
  const arm = (
    <g>
      <line x1="0" y1="0" x2="0" y2="-46" />
      <polyline points="-9,-22 0,-31 9,-22" fill="none" />
      <polyline points="-7,-36 0,-42 7,-36" fill="none" />
      <line x1="0" y1="-14" x2="-6" y2="-20" />
      <line x1="0" y1="-14" x2="6" y2="-20" />
    </g>
  );
  return (
    <svg width={size} height={size} viewBox="-50 -50 100 100" stroke="#a8c8e2" strokeWidth="2" strokeLinecap="round">
      {[0, 60, 120, 180, 240, 300].map((r) => (
        <g key={r} transform={`rotate(${r})`}>{arm}</g>
      ))}
      <circle r="5" fill="none" />
    </svg>
  );
}

export default function FrostFlakes() {
  return (
    <div aria-hidden className="winter-motion pointer-events-none absolute inset-0 overflow-hidden">
      {FLAKES.map((f, i) => (
        <div
          key={i}
          className="absolute"
          style={{ left: f.left, top: f.top, opacity: f.op, animation: `frost-turn ${f.duration}s linear infinite` }}
        >
          <Crystal size={f.size} />
        </div>
      ))}
    </div>
  );
}
