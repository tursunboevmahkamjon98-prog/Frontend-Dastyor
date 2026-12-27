import Bulb from "./Bulb";

/* A string of small glowing lights hanging under the header: the New Year
 * accent of the site. A thin wire sags in even swags across the full width,
 * and each swag carries two bulbs in red, gold, green and blue that glow on
 * and off out of step. The wire is SVG stretched to the width (its stroke
 * kept at 1px), while the bulbs are positioned elements, so they stay round
 * at any width. Pure decoration: aria-hidden, pointer-events-none,
 * absolutely positioned by the caller; on phones every other bulb is
 * hidden so the string doesn't look crowded; still under prefers-reduced-motion
 * via .winter-motion. */
const SWAGS = 14;
const SAG = 16; // px, depth of each swag
const BULB_T = [0.3, 0.7] as const; // where along a swag the bulbs hang

function sagAt(t: number) {
  return 2 + SAG * 4 * t * (1 - t);
}

export default function Garland({ className = "" }: { className?: string }) {
  const wire = Array.from({ length: SWAGS }, (_, i) => {
    const x0 = (i / SWAGS) * 100;
    const x1 = ((i + 1) / SWAGS) * 100;
    // A quadratic whose control point sits at twice the sag reaches the
    // same depth at its middle as sagAt(0.5).
    return `M${x0},2 Q${(x0 + x1) / 2},${2 + SAG * 2} ${x1},2`;
  }).join(" ");

  const bulbs = Array.from({ length: SWAGS }, (_, i) =>
    BULB_T.map((t, j) => ({ left: ((i + t) / SWAGS) * 100, top: sagAt(t), k: i * 2 + j, second: j === 1 })),
  ).flat();

  return (
    <div aria-hidden className={`winter-motion pointer-events-none ${className}`}>
      <svg
        className="absolute inset-x-0 top-0 h-8 w-full overflow-visible"
        viewBox="0 0 100 32"
        preserveAspectRatio="none"
      >
        <path
          d={wire}
          fill="none"
          stroke="rgba(60, 35, 30, 0.45)"
          strokeWidth="1"
          vectorEffect="non-scaling-stroke"
        />
      </svg>
      {bulbs.map((b) => {
        return (
          <span
            key={b.k}
            className={`absolute ${b.second ? "hidden sm:block" : "block"}`}
            style={{ left: `${b.left}%`, top: b.top - 1, transform: "translateX(-50%)" }}
          >
            <Bulb i={(b.k >> 1) + (b.second ? 2 : 0)} height={24} />
          </span>
        );
      })}
    </div>
  );
}
