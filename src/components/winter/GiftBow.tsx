import NyArt from "./NyArt";

/* A gold gift bow sitting on the top edge of a card. */
export default function GiftBow({ className = "" }: { className?: string }) {
  return <NyArt name="bant" className={className} style={{ filter: "drop-shadow(0 5px 6px rgba(120, 60, 20, 0.28))" }} />;
}
