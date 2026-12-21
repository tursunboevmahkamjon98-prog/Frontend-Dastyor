import { HEAVY_WINTER_DECOR } from "./season";
/* A chunky dollop of snow draping over one corner of a button or card —
 * several overlapping rounded lobes (not a thin line), with an irregular
 * drippy bottom edge, the way real snow piles on an edge and partly melts
 * into uneven drips. Matches the "snow corner" look used on stat-card UIs
 * (e.g. TryHackMe's profile cards), not a repeating pattern — one blob per
 * corner. Pure decoration: aria-hidden, pointer-events-none, absolutely
 * positioned by the caller so it never affects real layout. */
export default function SnowCorner({
  className = "",
  /** Mirror horizontally — for a top-right corner instead of top-left. */
  flip = false,
}: {
  className?: string;
  flip?: boolean;
}) {
  if (!HEAVY_WINTER_DECOR) return null;
  return (
    <svg
      aria-hidden
      viewBox="0 0 64 34"
      className={className}
      style={{
        transform: flip ? "scaleX(-1)" : undefined,
        filter: "drop-shadow(0 2px 2px rgba(15, 23, 42, 0.16))",
      }}
    >
      {/* Overlapping lobes read as one soft mound, not separate bubbles —
          they all sit low enough that their tops merge into a single
          rolling silhouette. */}
      <ellipse cx="10" cy="10" rx="13" ry="11" fill="#ffffff" />
      <ellipse cx="26" cy="7" rx="15" ry="12" fill="#ffffff" />
      <ellipse cx="44" cy="11" rx="13" ry="10" fill="#ffffff" />
      {/* Irregular drippy lower boundary, melting unevenly off the mound. */}
      <path
        d="M0,9 C4,17 7,21 11,20 C15,19 15,14 20,15 C25,16 23,23 29,23
           C35,23 33,16 39,15 C45,14 44,20 50,20 C55,20 57,15 60,9
           L60,0 L0,0 Z"
        fill="#ffffff"
      />
    </svg>
  );
}
