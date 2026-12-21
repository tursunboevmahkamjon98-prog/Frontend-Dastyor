/* A tall, minimal Christmas tree in line art (green outline, gold star,
 * small twinkling lights) to frame a narrow section from the sides on wide
 * screens. Pure decoration, absolutely positioned by the caller. */
const LIGHTS: [x: number, y: number, c: string][] = [
  [70, 62, "#ef4444"], [52, 96, "#f5b301"], [88, 104, "#22c55e"], [40, 140, "#f97316"],
  [74, 150, "#ef4444"], [102, 146, "#f5b301"], [30, 188, "#22c55e"], [62, 196, "#f5b301"],
  [96, 194, "#ef4444"], [118, 186, "#f97316"],
];

export default function LineTree({ className = "" }: { className?: string }) {
  return (
    <svg aria-hidden viewBox="0 0 140 250" className={`winter-motion pointer-events-none ${className}`}>
      <g fill="none" stroke="#5f9a7c" strokeWidth="2.2" strokeLinejoin="round" strokeLinecap="round" opacity="0.8">
        <path d="M70,30 L100,80 L84,80 L114,130 L94,130 L128,210 L12,210 L46,130 L26,130 L56,80 L40,80 Z" />
        <path d="M58,226 L82,226 M64,210 L64,226 M76,210 L76,226" />
      </g>
      <path d="M38,80 C56,92 82,92 100,80 M26,130 C56,146 92,146 114,130" fill="none" stroke="#e0b44a" strokeWidth="1.4" strokeDasharray="2 4" opacity="0.8" />
      <path d="M70,6 L75,20 L90,20 L78,29 L82,44 L70,35 L58,44 L62,29 L50,20 L65,20 Z" fill="#f2b51c" />
      {LIGHTS.map(([x, y, c], i) => (
        <circle key={i} cx={x} cy={y} r="3.6" fill={c}
          style={{ animation: `tree-light ${2 + (i % 4) * 0.5}s ease-in-out ${-i * 0.4}s infinite` }} />
      ))}
    </svg>
  );
}
