/* One 3D Christmas-tree light: a rendered picture (public/art3d/ny) with a
 * soft halo behind it that glows on and off. `i` picks the colour and puts
 * neighbours out of step. */
const BULBS = [
  ["qizil", "#ef4444"],
  ["oltin", "#fbbf24"],
  ["yashil", "#22c55e"],
  ["kok", "#38bdf8"],
] as const;

export default function Bulb({ i, height = 24 }: { i: number; height?: number }) {
  const [name, glow] = BULBS[i % BULBS.length];
  return (
    <span className="relative block" style={{ height, width: Math.round(height * 0.48) }}>
      <span
        className="absolute inset-x-[-70%] bottom-[-20%] top-[15%] rounded-full"
        style={{
          background: `radial-gradient(closest-side, ${glow}99, transparent)`,
          animation: `tree-light ${2.4 + (i % 5) * 0.35}s ease-in-out ${-((i * 0.37) % 3)}s infinite`,
        }}
      />
      {/* eslint-disable-next-line @next/next/no-img-element -- 2 KB decoration, already sized */}
      <img src={`/art3d/ny/chiroq-${name}.webp`} alt="" draggable={false} className="relative block h-full w-full" />
    </span>
  );
}
