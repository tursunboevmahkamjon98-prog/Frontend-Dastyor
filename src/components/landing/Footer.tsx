"use client";

import { useT } from "@/lib/i18n";
import { NAV_LINKS } from "./constants";
import SnowEdge from "@/components/winter/SnowEdge";
import PineBranch from "@/components/winter/PineBranch";

export default function Footer() {
  const t = useT();

  return (
    <footer className="relative border-t border-border-light py-8">
      <SnowEdge flip className="pointer-events-none absolute inset-x-0 -top-[34px] z-10 h-9 w-full" />
      <PineBranch className="pointer-events-none absolute bottom-0 right-2 hidden h-16 w-auto opacity-90 sm:block" />
      <div className="mx-auto flex w-full max-w-6xl flex-col items-center gap-4 px-4 text-center sm:flex-row sm:justify-between sm:text-left">
        <div className="flex items-center gap-2">
          <img src="/brand/rahnamo-mark-tight.png" alt="" className="h-11 w-auto" />
          <span className="text-sm font-semibold text-text-primary">Rahnamo</span>
        </div>
        <nav className="flex flex-wrap items-center justify-center gap-x-5 gap-y-1">
          {NAV_LINKS.map((l) => (
            <a key={l.href} href={l.href} className="text-xs font-medium text-text-secondary hover:text-primary">
              {t(l.label)}
            </a>
          ))}
        </nav>
        <p className="text-xs text-text-tertiary">© {new Date().getFullYear()} Rahnamo. {t("landing.footer.rights")}</p>
      </div>
    </footer>
  );
}
