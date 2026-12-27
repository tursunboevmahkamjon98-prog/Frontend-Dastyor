import type { ReactNode } from "react";
import Art3D, { type Art } from "@/components/Art3D";
import SnowEdge from "@/components/winter/SnowEdge";

/** The banner on top of a section: title, one line of text and the section's
 *  own 3D picture. Kept low so the content starts on the first screen. */
export default function PageHero({ art, title, subtitle, children, className = "" }: {
  art: Art;
  title: string;
  subtitle?: string;
  /** Extra line under the text (a button, a badge). */
  children?: ReactNode;
  className?: string;
}) {
  return (
    <header className={`relative mb-5 flex min-h-28 items-center overflow-hidden rounded-3xl bg-gradient-to-br from-primary-dark via-primary to-orange-500 px-5 py-4 text-white shadow-[0_4px_0_0_#8f1414,0_18px_32px_-16px_rgba(220,38,38,0.6)] sm:px-7 ${className}`}>
      <span className="pointer-events-none absolute -right-6 top-1/2 h-44 w-44 -translate-y-1/2 rounded-full bg-amber-200/30 blur-2xl" aria-hidden />
      <SnowEdge flip className="pointer-events-none absolute inset-x-0 bottom-0 h-3 w-full opacity-90" />
      <div className="relative min-w-0 flex-1 pb-1">
        <h1 className="text-xl font-extrabold tracking-tight sm:text-2xl">{title}</h1>
        {subtitle && <p className="mt-1 max-w-xl text-sm leading-snug text-white/85">{subtitle}</p>}
        {children && <div className="mt-3">{children}</div>}
      </div>
      <Art3D name={art} size={112} priority className="relative -my-2 ml-3 h-20 w-20 drop-shadow-[0_10px_12px_rgba(70,8,8,0.4)] sm:h-28 sm:w-28" />
    </header>
  );
}
