import NyArt from "./NyArt";

/* The decorated 3D Christmas tree that frames a narrow section from the
 * sides on wide screens, standing on a soft shadow. */
export default function LineTree({ className = "" }: { className?: string }) {
  return (
    <div aria-hidden className={`pointer-events-none ${className}`}>
      <NyArt name="archa" className="relative z-[1] block w-full" />
      <span className="mx-auto -mt-4 block h-5 w-3/5 rounded-full bg-[radial-gradient(closest-side,rgba(41,19,21,0.22),transparent)]" />
    </div>
  );
}
