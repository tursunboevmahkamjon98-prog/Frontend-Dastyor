/* New Year snowfall, mounted once in the root layout. Kept calm on purpose:
 * small and medium flakes falling slowly, no sparkles or ice
 * particles, so the season shows without the site looking like a toy.
 * Fixed positions (no Math.random) so server and client render the same
 * markup. aria-hidden, pointer-events-none, never affects layout, and
 * `.winter-motion` switches it off for prefers-reduced-motion
 * (see globals.css). */
const FLAKES = [
  { left: "3%", size: 12, duration: 18, delay: -3, drift: 18, opacity: 0.8 },
  { left: "9%", size: 8, duration: 21, delay: -12, drift: -14, opacity: 0.6 },
  { left: "15%", size: 11, duration: 19, delay: -7, drift: 20, opacity: 0.75 },
  { left: "21%", size: 8, duration: 23, delay: -17, drift: -16, opacity: 0.55 },
  { left: "28%", size: 13, duration: 20, delay: -1, drift: 16, opacity: 0.8 },
  { left: "34%", size: 9, duration: 22, delay: -10, drift: -18, opacity: 0.6 },
  { left: "40%", size: 11, duration: 18, delay: -15, drift: 14, opacity: 0.7 },
  { left: "47%", size: 8, duration: 24, delay: -5, drift: -12, opacity: 0.55 },
  { left: "53%", size: 12, duration: 19, delay: -19, drift: 18, opacity: 0.8 },
  { left: "59%", size: 9, duration: 22, delay: -8, drift: -16, opacity: 0.6 },
  { left: "65%", size: 13, duration: 20, delay: -13, drift: 16, opacity: 0.8 },
  { left: "72%", size: 8, duration: 23, delay: -2, drift: -14, opacity: 0.55 },
  { left: "78%", size: 11, duration: 18, delay: -11, drift: 20, opacity: 0.75 },
  { left: "84%", size: 9, duration: 21, delay: -18, drift: -18, opacity: 0.6 },
  { left: "90%", size: 12, duration: 19, delay: -6, drift: 14, opacity: 0.8 },
  { left: "96%", size: 8, duration: 24, delay: -14, drift: -12, opacity: 0.55 },
  { left: "6%", size: 10, duration: 20, delay: -9, drift: -16, opacity: 0.7 },
  { left: "12%", size: 14, duration: 17, delay: -4, drift: 18, opacity: 0.85 },
  { left: "24%", size: 9, duration: 21, delay: -13, drift: 14, opacity: 0.6 },
  { left: "31%", size: 15, duration: 18, delay: -7, drift: -18, opacity: 0.85 },
  { left: "43%", size: 10, duration: 22, delay: -19, drift: 16, opacity: 0.65 },
  { left: "50%", size: 14, duration: 17, delay: -11, drift: -14, opacity: 0.85 },
  { left: "56%", size: 9, duration: 23, delay: -3, drift: 18, opacity: 0.6 },
  { left: "68%", size: 15, duration: 18, delay: -16, drift: -16, opacity: 0.85 },
  { left: "75%", size: 10, duration: 21, delay: -8, drift: 14, opacity: 0.65 },
  { left: "81%", size: 14, duration: 17, delay: -20, drift: -18, opacity: 0.85 },
  { left: "87%", size: 9, duration: 22, delay: -1, drift: 16, opacity: 0.6 },
  { left: "99%", size: 13, duration: 19, delay: -12, drift: -14, opacity: 0.8 },
] as const;

export default function WinterDecorations() {
  return (
    <div
      aria-hidden
      className="winter-motion pointer-events-none fixed inset-0 z-[70] overflow-hidden"
    >
      {FLAKES.map((f, i) => (
        <span
          key={i}
          className="absolute top-0 select-none"
          style={{
            left: f.left,
            opacity: f.opacity,
            fontSize: f.size,
            color: "#d6e8f7",
            textShadow: "0 0 1px rgba(40, 70, 100, 0.45), 0 1px 2px rgba(15, 23, 42, 0.2)",
            animation: `snowfall-drift ${f.duration}s linear ${f.delay}s infinite`,
            ["--snow-drift" as string]: `${f.drift}px`,
          }}
        >
          ❄
        </span>
      ))}
    </div>
  );
}
