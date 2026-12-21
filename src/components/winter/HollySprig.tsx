/* A sprig of holly: two glossy leaves and three red berries. A small,
 * classic accent for a form or card corner. Pure decoration. */
export default function HollySprig({ className = "" }: { className?: string }) {
  return (
    <svg aria-hidden viewBox="0 0 80 52" className={`pointer-events-none ${className}`}
      style={{ filter: "drop-shadow(0 2px 3px rgba(20, 60, 30, 0.25))" }}>
      <path d="M40,30 C34,22 26,24 22,18 C20,24 14,22 10,26 C14,28 12,34 16,38 C22,34 28,38 32,34 C30,32 34,32 40,30 Z" fill="#2f7d4f" />
      <path d="M40,30 C46,22 54,24 58,18 C60,24 66,22 70,26 C66,28 68,34 64,38 C58,34 52,38 48,34 C50,32 46,32 40,30 Z" fill="#256b42" />
      <path d="M40,30 C30,30 20,28 13,27 M40,30 C50,30 60,28 67,27" stroke="#9fd3ad" strokeOpacity="0.6" strokeWidth="0.8" fill="none" />
      <circle cx="36" cy="32" r="5" fill="#dc2626" />
      <circle cx="45" cy="33" r="5" fill="#ef4444" />
      <circle cx="40" cy="25" r="5" fill="#b91c1c" />
      <circle cx="34.5" cy="30.5" r="1.4" fill="#fff" opacity="0.7" />
      <circle cx="43.5" cy="31.5" r="1.4" fill="#fff" opacity="0.7" />
      <circle cx="38.5" cy="23.5" r="1.4" fill="#fff" opacity="0.7" />
    </svg>
  );
}
