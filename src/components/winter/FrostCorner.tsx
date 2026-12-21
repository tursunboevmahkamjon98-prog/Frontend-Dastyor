import { HEAVY_WINTER_DECOR } from "./season";
/* Subtle frost-on-glass pattern for a page corner — fern-like branching
 * strokes, meant to sit at very low opacity so it reads as atmosphere, not
 * a new UI element. Pure decoration: aria-hidden, pointer-events-none. */
export default function FrostCorner({ className = "" }: { className?: string }) {
  if (!HEAVY_WINTER_DECOR) return null;
  return (
    <svg aria-hidden viewBox="0 0 160 160" className={className} fill="none" stroke="#ffffff">
      <g strokeWidth="1.4" strokeLinecap="round" opacity="0.55">
        <path d="M0 0 L62 62" />
        <path d="M14 0 L14 14 M28 0 L24 20 M0 14 L14 14 M0 28 L20 24" />
        <path d="M34 34 L28 40 M34 34 L42 36 M34 34 L30 26" />
        <path d="M0 0 L90 22" />
        <path d="M34 8.5 L34 18 M50 13 L46 20" />
        <path d="M0 0 L22 90" />
        <path d="M8.5 34 L18 34 M13 50 L20 46" />
      </g>
    </svg>
  );
}
