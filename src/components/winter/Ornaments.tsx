import NyArt from "./NyArt";

/* Christmas-tree baubles hanging from the top edge of the hero on thin
 * threads, swaying gently. Metallic gold and silver read as festive but
 * grown-up on the red gradient. Each one is a 3D render at the end of a
 * 1px thread; the whole piece swings from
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
  hideBelow?: "lg";
}[] = [
  { left: "3.5%", thread: 38, size: 46, finish: "gold", swing: 5.5 },
  { left: "47%", thread: 34, size: 34, finish: "silver", swing: 6, hideBelow: "lg" },
  { left: "96.5%", thread: 46, size: 34, finish: "silver", swing: 7 },
];

const HIDE = { lg: "hidden lg:block" } as const;

export default function Ornaments() {
  return (
    <div aria-hidden className="winter-motion pointer-events-none absolute inset-x-0 top-0 -z-0">
      {BALLS.map((b, i) => {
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
            <NyArt
              name={b.finish === "gold" ? "shar-oltin" : "shar-kumush"}
              className="-mt-px block max-w-none"
              style={{ width: b.size, marginLeft: -b.size / 2 + 0.5, filter: "drop-shadow(0 6px 8px rgba(60, 10, 10, 0.35))" }}
            />
          </div>
        );
      })}
    </div>
  );
}
