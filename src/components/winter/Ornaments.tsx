/* Christmas-tree baubles hanging from the top edge of the hero on thin
 * threads, swaying gently. Metallic gold and silver read as festive but
 * grown-up on the red gradient. Each one is an SVG ball (radial gradient,
 * cap, highlight) at the end of a 1px thread; the whole piece swings from
 * the thread's top. Pure decoration: aria-hidden, pointer-events-none,
 * placed inside the hero (overflow-hidden, relative), still under
 * prefers-reduced-motion via .winter-motion. */
type Finish = "gold" | "silver";

const BALLS: {
  left: string;
  thread: number;
  size: number;
  finish: Finish;
  swing: number;
  hideBelow?: "md" | "lg";
}[] = [
  { left: "3.5%", thread: 64, size: 34, finish: "gold", swing: 5.5 },
  { left: "8%", thread: 118, size: 26, finish: "silver", swing: 6.5, hideBelow: "md" },
  { left: "47%", thread: 34, size: 24, finish: "silver", swing: 6, hideBelow: "lg" },
  { left: "91%", thread: 96, size: 32, finish: "gold", swing: 5, hideBelow: "md" },
  { left: "96.5%", thread: 46, size: 24, finish: "silver", swing: 7 },
];

const STOPS: Record<Finish, [string, string, string]> = {
  gold: ["#fff6cf", "#f2b51c", "#9a5d00"],
  silver: ["#ffffff", "#dde5ec", "#7d8d9c"],
};

const HIDE = { md: "hidden md:block", lg: "hidden lg:block" } as const;

export default function Ornaments() {
  return (
    <div aria-hidden className="winter-motion pointer-events-none absolute inset-x-0 top-0 -z-0">
      {BALLS.map((b, i) => {
        const [hi, mid, lo] = STOPS[b.finish];
        const id = `ornament-${i}`;
        return (
          <div
            key={i}
            className={`absolute top-0 ${b.hideBelow ? HIDE[b.hideBelow] : ""}`}
            style={{
              left: b.left,
              transformOrigin: "50% 0",
              animation: `ornament-swing ${b.swing}s ease-in-out ${-i * 1.1}s infinite`,
            }}
          >
            <span className="mx-auto block w-px bg-white/60" style={{ height: b.thread }} />
            <svg
              width={b.size}
              height={b.size + 6}
              viewBox="0 0 40 46"
              className="-mt-px block"
              style={{ marginLeft: -b.size / 2 + 0.5, filter: "drop-shadow(0 6px 8px rgba(60, 10, 10, 0.35))" }}
            >
              <defs>
                <radialGradient id={id} cx="35%" cy="40%" r="70%">
                  <stop offset="0%" stopColor={hi} />
                  <stop offset="45%" stopColor={mid} />
                  <stop offset="100%" stopColor={lo} />
                </radialGradient>
              </defs>
              <rect x="15" y="0" width="10" height="7" rx="1.5" fill={lo} />
              <rect x="15" y="1" width="10" height="2" fill={hi} opacity="0.6" />
              <circle cx="20" cy="26" r="19" fill={`url(#${id})`} />
              <ellipse cx="13" cy="18" rx="4.5" ry="3" fill="#fff" opacity="0.55" transform="rotate(-30 13 18)" />
              <path d="M3 28 Q20 34 37 28" stroke="#fff" strokeOpacity="0.35" strokeWidth="1.2" fill="none" />
            </svg>
          </div>
        );
      })}
    </div>
  );
}
