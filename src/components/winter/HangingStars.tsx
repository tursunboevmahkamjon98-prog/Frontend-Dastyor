/* Gold paper stars hanging on threads of different lengths from the top of
 * a panel, turning slightly as they sway. Pure decoration. */
const STARS = [
  { left: "44%", thread: 70, size: 30, swing: 6 },
  { left: "58%", thread: 130, size: 22, swing: 7.5 },
  { left: "74%", thread: 46, size: 26, swing: 6.5 },
  { left: "88%", thread: 104, size: 34, swing: 5.5 },
] as const;

export default function HangingStars({ className = "" }: { className?: string }) {
  return (
    <div aria-hidden className={`winter-motion pointer-events-none absolute inset-x-0 top-0 ${className}`}>
      {STARS.map((s, i) => (
        <div
          key={i}
          className="absolute top-0"
          style={{ left: s.left, transformOrigin: "50% 0", animation: `ornament-swing ${s.swing}s ease-in-out ${-i * 1.3}s infinite` }}
        >
          <span className="mx-auto block w-px bg-amber-700/40" style={{ height: s.thread }} />
          <svg width={s.size} height={s.size} viewBox="0 0 40 40" className="-mt-1 block"
            style={{ marginLeft: -s.size / 2 + 0.5, filter: "drop-shadow(0 4px 6px rgba(146, 64, 14, 0.3))" }}>
            <defs>
              <linearGradient id={`star-gold-${i}`} x1="0" y1="0" x2="1" y2="1">
                <stop offset="0%" stopColor="#fde68a" />
                <stop offset="55%" stopColor="#f2b51c" />
                <stop offset="100%" stopColor="#b7791f" />
              </linearGradient>
            </defs>
            <path d="M20,2 L25,15 L39,15 L28,24 L32,38 L20,29 L8,38 L12,24 L1,15 L15,15 Z" fill={`url(#star-gold-${i})`} />
            <path d="M20,2 L20,29 M1,15 L28,24 M39,15 L12,24" stroke="#fff" strokeOpacity="0.25" strokeWidth="0.8" />
          </svg>
        </div>
      ))}
    </div>
  );
}
