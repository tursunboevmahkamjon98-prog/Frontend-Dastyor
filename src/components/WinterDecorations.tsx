/* Site-wide ambient winter layer — mounted once in the root layout so it
 * sits over every page: landing, login/register, dashboard. Three kinds of
 * motion, each a separate concern:
 *   1. Falling snow (FLAKES) — varied size/speed/rotation, plus a nested
 *      "gust" sway so the fall doesn't read as a straight mechanical drop.
 *   2. Floating ice particles (PARTICLES) — near-static atmosphere, much
 *      subtler than the snow.
 *   3. Soft sparkle twinkle (SPARKLES) — reuses the landing hero's existing
 *      twinkle keyframe for a consistent "magic glint" language.
 * Fixed positions (no Math.random) so server and client render the same
 * markup. Pure decoration: aria-hidden, pointer-events-none, never affects
 * layout. `.winter-motion` lets prefers-reduced-motion switch all of it off
 * at once (see globals.css). */
const FLAKES = [
  { left: "2%", size: 16, duration: 11, delay: -2, drift: 24, opacity: 0.95, gust: 7 },
  { left: "8%", size: 10, duration: 9, delay: -6, drift: -18, opacity: 0.75, gust: 6 },
  { left: "14%", size: 20, duration: 14, delay: -1, drift: 30, opacity: 1, gust: 8 },
  { left: "20%", size: 12, duration: 10, delay: -8, drift: -22, opacity: 0.7, gust: 5 },
  { left: "27%", size: 17, duration: 13, delay: -4, drift: 18, opacity: 0.9, gust: 9 },
  { left: "33%", size: 9, duration: 8, delay: -3, drift: -14, opacity: 0.65, gust: 6 },
  { left: "39%", size: 22, duration: 16, delay: -10, drift: 26, opacity: 1, gust: 7 },
  { left: "45%", size: 11, duration: 9, delay: -5, drift: -20, opacity: 0.7, gust: 5 },
  { left: "51%", size: 18, duration: 12, delay: -7, drift: 22, opacity: 0.95, gust: 8 },
  { left: "57%", size: 10, duration: 10, delay: -1, drift: -16, opacity: 0.7, gust: 6 },
  { left: "63%", size: 21, duration: 15, delay: -9, drift: 28, opacity: 1, gust: 9 },
  { left: "69%", size: 12, duration: 9, delay: -3, drift: -24, opacity: 0.7, gust: 5 },
  { left: "75%", size: 16, duration: 13, delay: -6, drift: 20, opacity: 0.9, gust: 7 },
  { left: "81%", size: 9, duration: 8, delay: -2, drift: -12, opacity: 0.65, gust: 6 },
  { left: "87%", size: 19, duration: 14, delay: -11, drift: 24, opacity: 0.95, gust: 8 },
  { left: "93%", size: 11, duration: 10, delay: -4, drift: -18, opacity: 0.7, gust: 5 },
  { left: "97%", size: 15, duration: 12, delay: -8, drift: 16, opacity: 0.85, gust: 6 },
  { left: "5%", size: 13, duration: 17, delay: -13, drift: -20, opacity: 0.55, gust: 10 },
  { left: "23%", size: 11, duration: 18, delay: -5, drift: 20, opacity: 0.5, gust: 9 },
  { left: "48%", size: 14, duration: 19, delay: -9, drift: -24, opacity: 0.55, gust: 11 },
  { left: "71%", size: 10, duration: 16, delay: -2, drift: 18, opacity: 0.5, gust: 8 },
  { left: "90%", size: 12, duration: 20, delay: -14, drift: -22, opacity: 0.55, gust: 10 },
  { left: "11%", size: 13, duration: 12, delay: -3, drift: 20, opacity: 0.6, gust: 7 },
  { left: "17%", size: 18, duration: 10, delay: -7, drift: -26, opacity: 0.85, gust: 9 },
  { left: "30%", size: 10, duration: 15, delay: -2, drift: 16, opacity: 0.5, gust: 6 },
  { left: "36%", size: 15, duration: 9, delay: -9, drift: -18, opacity: 0.8, gust: 8 },
  { left: "42%", size: 9, duration: 13, delay: -4, drift: 22, opacity: 0.55, gust: 10 },
  { left: "54%", size: 19, duration: 11, delay: -6, drift: -24, opacity: 0.9, gust: 7 },
  { left: "60%", size: 11, duration: 17, delay: -1, drift: 18, opacity: 0.6, gust: 9 },
  { left: "66%", size: 14, duration: 10, delay: -8, drift: -20, opacity: 0.75, gust: 6 },
  { left: "78%", size: 20, duration: 14, delay: -5, drift: 26, opacity: 1, gust: 8 },
  { left: "84%", size: 9, duration: 9, delay: -3, drift: -14, opacity: 0.5, gust: 11 },
  { left: "95%", size: 16, duration: 12, delay: -10, drift: 20, opacity: 0.85, gust: 7 },
  { left: "1%", size: 11, duration: 16, delay: -12, drift: -22, opacity: 0.55, gust: 9 },
  { left: "9%", size: 17, duration: 11, delay: -4, drift: 24, opacity: 0.9, gust: 8 },
  { left: "19%", size: 10, duration: 19, delay: -6, drift: -16, opacity: 0.5, gust: 10 },
  { left: "26%", size: 13, duration: 13, delay: -2, drift: 18, opacity: 0.65, gust: 6 },
  { left: "35%", size: 21, duration: 15, delay: -11, drift: -28, opacity: 1, gust: 9 },
  { left: "44%", size: 9, duration: 10, delay: -7, drift: 14, opacity: 0.5, gust: 7 },
  { left: "53%", size: 15, duration: 18, delay: -3, drift: -20, opacity: 0.8, gust: 11 },
  { left: "62%", size: 12, duration: 9, delay: -9, drift: 22, opacity: 0.6, gust: 8 },
  { left: "73%", size: 18, duration: 14, delay: -5, drift: -24, opacity: 0.95, gust: 6 },
  { left: "88%", size: 10, duration: 17, delay: -1, drift: 16, opacity: 0.55, gust: 9 },
  { left: "99%", size: 14, duration: 12, delay: -8, drift: -18, opacity: 0.75, gust: 10 },
] as const;

const PARTICLES = [
  { top: "12%", left: "18%", size: 3, duration: 9, delay: -1, x: 14, y: -18, op: 0.3 },
  { top: "30%", left: "64%", size: 2, duration: 11, delay: -4, x: -10, y: -22, op: 0.25 },
  { top: "55%", left: "8%", size: 3, duration: 8, delay: -2, x: 16, y: -12, op: 0.35 },
  { top: "70%", left: "82%", size: 2, duration: 12, delay: -6, x: -12, y: -20, op: 0.3 },
  { top: "22%", left: "40%", size: 2, duration: 10, delay: -3, x: 10, y: -16, op: 0.25 },
  { top: "85%", left: "33%", size: 3, duration: 9, delay: -5, x: -14, y: -18, op: 0.3 },
  { top: "40%", left: "92%", size: 2, duration: 13, delay: -7, x: 12, y: -14, op: 0.25 },
  { top: "65%", left: "50%", size: 2, duration: 10, delay: -1, x: -8, y: -20, op: 0.3 },
  { top: "15%", left: "72%", size: 2, duration: 11, delay: -3, x: -10, y: -16, op: 0.3 },
  { top: "48%", left: "15%", size: 3, duration: 9, delay: -5, x: 12, y: -18, op: 0.3 },
  { top: "78%", left: "60%", size: 2, duration: 10, delay: -2, x: -14, y: -14, op: 0.25 },
  { top: "35%", left: "88%", size: 3, duration: 12, delay: -6, x: 10, y: -20, op: 0.3 },
] as const;

const SPARKLES = [
  { top: "8%", left: "30%", size: 10, duration: 5 },
  { top: "46%", left: "75%", size: 8, duration: 6 },
  { top: "68%", left: "20%", size: 9, duration: 4.5 },
  { top: "20%", left: "88%", size: 7, duration: 5.5 },
] as const;

export default function WinterDecorations() {
  return (
    <div
      aria-hidden
      className="winter-motion pointer-events-none fixed inset-0 z-[70] overflow-hidden"
    >
      {FLAKES.map((f, i) => (
        <span
          key={`flake-${i}`}
          className="absolute top-0 select-none"
          style={{
            left: f.left,
            opacity: f.opacity,
            animation: `snowfall-drift ${f.duration}s linear ${f.delay}s infinite`,
            ["--snow-drift" as string]: `${f.drift}px`,
          }}
        >
          <span
            className="block select-none"
            style={{
              fontSize: f.size,
              color: "#eaf6ff",
              textShadow: "0 1px 2px rgba(15, 23, 42, 0.35)",
              animation: `winter-gust ${f.gust}s ease-in-out infinite`,
            }}
          >
            ❄
          </span>
        </span>
      ))}

      {PARTICLES.map((p, i) => (
        <span
          key={`particle-${i}`}
          className="absolute rounded-full bg-white"
          style={{
            top: p.top,
            left: p.left,
            width: p.size,
            height: p.size,
            animation: `winter-particle-drift ${p.duration}s ease-in-out ${p.delay}s infinite`,
            ["--particle-x" as string]: `${p.x}px`,
            ["--particle-y" as string]: `${p.y}px`,
            ["--particle-op" as string]: p.op,
          }}
        />
      ))}

      {SPARKLES.map((s, i) => (
        <span
          key={`sparkle-${i}`}
          className="absolute select-none text-white"
          style={{
            top: s.top,
            left: s.left,
            fontSize: s.size,
            animation: `landing-sparkle-twinkle ${s.duration}s ease-in-out infinite`,
            animationDelay: `-${i * 1.3}s`,
          }}
        >
          ✦
        </span>
      ))}
    </div>
  );
}
