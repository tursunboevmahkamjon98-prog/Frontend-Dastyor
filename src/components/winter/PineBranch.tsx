import { HEAVY_WINTER_DECOR } from "./season";
/* Small snow-covered pine branch for an otherwise-empty decorative corner
 * (e.g. the auth pages' illustration panel, a footer corner). Pure
 * decoration: aria-hidden, pointer-events-none, sized by className so it
 * never reserves layout space of its own — place it absolutely. */
export default function PineBranch({ className = "" }: { className?: string }) {
  if (!HEAVY_WINTER_DECOR) return null;
  return (
    <svg aria-hidden viewBox="0 0 140 110" className={className}>
      {/* three overlapping sprigs, back-to-front */}
      <g stroke="#2f6e4e" strokeWidth="3" strokeLinecap="round" fill="none" opacity="0.9">
        <path d="M70 104 L40 70 M40 70 L24 58 M40 70 L48 54 M40 70 L30 80" />
        <path d="M70 104 L70 58 M70 58 L56 42 M70 58 L84 42 M70 58 L62 70 M70 58 L78 70" />
        <path d="M70 104 L100 72 M100 72 L116 60 M100 72 L108 56 M100 72 L92 82" />
      </g>
      {/* snow sitting on top of each branch line */}
      <g fill="#ffffff">
        <ellipse cx="40" cy="68" rx="11" ry="5" />
        <ellipse cx="24" cy="57" rx="7" ry="3.5" />
        <ellipse cx="48" cy="53" rx="6" ry="3" />
        <ellipse cx="70" cy="56" rx="12" ry="5.5" />
        <ellipse cx="56" cy="41" rx="6.5" ry="3" />
        <ellipse cx="84" cy="41" rx="6.5" ry="3" />
        <ellipse cx="100" cy="70" rx="11" ry="5" />
        <ellipse cx="116" cy="59" rx="6" ry="3" />
        <ellipse cx="108" cy="55" rx="5.5" ry="2.8" />
      </g>
      {/* a couple of small pinecones */}
      <g fill="#8a5a33">
        <ellipse cx="62" cy="72" rx="4.5" ry="7" />
        <ellipse cx="90" cy="84" rx="4" ry="6.2" />
      </g>
    </svg>
  );
}
