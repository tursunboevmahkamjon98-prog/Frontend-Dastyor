"use client";

import Link from "next/link";
import AuthTabletPreview from "./AuthTabletPreview";
import LocaleSwitcher from "./LocaleSwitcher";
import { useT } from "@/lib/i18n";
import HangingStars from "@/components/winter/HangingStars";
import HollySprig from "@/components/winter/HollySprig";
import SnowEdge from "@/components/winter/SnowEdge";

export default function AuthLayout({ children }: { children: React.ReactNode }) {
  const t = useT();
  return (
    <main className="flex min-h-screen bg-background">
      {}
      <div className="relative hidden w-[46%] shrink-0 overflow-hidden bg-surface-muted lg:flex lg:flex-col lg:justify-between lg:p-12">
        <div
          className="pointer-events-none absolute -left-24 -top-24 h-96 w-96 rounded-full bg-primary/10 blur-3xl"
          style={{ animation: "landing-blob-drift 18s ease-in-out infinite" }}
          aria-hidden
        />
        <div
          className="pointer-events-none absolute -bottom-32 -right-16 h-96 w-96 rounded-full bg-primary/10 blur-3xl"
          style={{ animation: "landing-blob-drift 22s ease-in-out infinite", animationDelay: "-8s" }}
          aria-hidden
        />
        <HangingStars />
        <SnowEdge flip className="pointer-events-none absolute inset-x-0 bottom-0 z-0 h-9 w-full" />

        <Link href="/" className="relative z-10 flex items-center gap-2.5 pb-2">
          {}
          <img src="/brand/rahnamo-mark-tight.png" alt="" className="h-14 w-auto" />
          <span className="text-lg font-bold text-text-primary">Rahnamo</span>
        </Link>

        <div className="relative z-10 flex flex-1 items-center justify-center py-8">
          <div className="relative w-full max-w-md">
            <div
              className="absolute inset-x-6 bottom-2 top-6 -z-10 rounded-[3rem] bg-gradient-to-b from-primary/15 via-primary/10 to-transparent shadow-[inset_0_8px_24px_rgba(220,38,38,0.08)]"
              aria-hidden
            />
            <AuthTabletPreview />
          </div>
        </div>
        <p className="relative z-10 pb-6 text-center text-sm font-semibold text-primary-dark">
          {t("newYear.authTagline")}
        </p>
      </div>

      {}
      <div className="relative flex flex-1 flex-col items-center justify-center px-4 py-10 sm:px-6">
        <LocaleSwitcher className="absolute right-4 top-4 sm:right-6 sm:top-6" />
        <div className="relative w-full max-w-sm" style={{ animation: "landing-reveal 0.5s ease-out both" }}>
          <HollySprig className="absolute -right-3 -top-6 w-20 rotate-12 sm:-right-8" />
          {children}
        </div>
      </div>
    </main>
  );
}
