import NyArt from "./NyArt";

/* Gold 3D stars hanging on threads of different lengths from the top of
 * a panel, turning slightly as they sway. Pure decoration. */
const STARS = [
  { left: "50%", thread: 22, size: 30, swing: 6 },
  { left: "64%", thread: 40, size: 24, swing: 7.5 },
  { left: "79%", thread: 16, size: 28, swing: 6.5 },
  { left: "93%", thread: 34, size: 32, swing: 5.5 },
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
          <NyArt name="yulduz" className="-mt-px block max-w-none"
            style={{ width: s.size, marginLeft: -s.size * 0.55, filter: "drop-shadow(0 4px 6px rgba(146, 64, 14, 0.3))" }} />
        </div>
      ))}
    </div>
  );
}
