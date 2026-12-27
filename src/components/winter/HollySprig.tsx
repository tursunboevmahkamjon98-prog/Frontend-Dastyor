import NyArt from "./NyArt";

/* A sprig of holly: two glossy leaves and three red berries, a classic
 * accent for a form or card corner. */
export default function HollySprig({ className = "" }: { className?: string }) {
  return <NyArt name="holly" className={className} style={{ filter: "drop-shadow(0 3px 4px rgba(20, 60, 30, 0.25))" }} />;
}
