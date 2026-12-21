/* A satin gift bow sitting on the top edge of a card: the examples section
 * shows what the teacher "unwraps". Red satin with a soft sheen and gold
 * edging. Pure decoration, absolutely positioned by the caller. */
export default function GiftBow({ className = "" }: { className?: string }) {
  return (
    <svg aria-hidden viewBox="0 0 140 84" className={`pointer-events-none ${className}`}
      style={{ filter: "drop-shadow(0 6px 8px rgba(120, 20, 20, 0.25))" }}>
      <defs>
        <linearGradient id="bow-satin" x1="0" y1="0" x2="0" y2="1">
          <stop offset="0%" stopColor="#f25555" />
          <stop offset="55%" stopColor="#d92323" />
          <stop offset="100%" stopColor="#a11515" />
        </linearGradient>
      </defs>
      {/* tails */}
      <path d="M64,40 L44,80 L54,76 L58,84 L70,44 Z" fill="url(#bow-satin)" />
      <path d="M76,40 L96,80 L86,76 L82,84 L70,44 Z" fill="url(#bow-satin)" />
      {/* loops */}
      <path d="M70,38 C54,10 16,6 14,26 C12,46 48,48 70,40 Z" fill="url(#bow-satin)" stroke="#f2b51c" strokeWidth="1.5" />
      <path d="M70,38 C86,10 124,6 126,26 C128,46 92,48 70,40 Z" fill="url(#bow-satin)" stroke="#f2b51c" strokeWidth="1.5" />
      <path d="M26,22 C34,16 50,20 60,32" stroke="#ffffff" strokeOpacity="0.45" strokeWidth="2" fill="none" strokeLinecap="round" />
      <path d="M114,22 C106,16 90,20 80,32" stroke="#ffffff" strokeOpacity="0.3" strokeWidth="2" fill="none" strokeLinecap="round" />
      {/* knot */}
      <rect x="60" y="28" width="20" height="18" rx="6" fill="#c41c1c" stroke="#f2b51c" strokeWidth="1.5" />
    </svg>
  );
}
