"use client";

import Image from "next/image";
import Link from "next/link";
import LocaleSwitcher from "./LocaleSwitcher";
import HeroScene from "@/components/landing/HeroScene";
import { useT } from "@/lib/i18n";
import HangingStars from "@/components/winter/HangingStars";
import SnowEdge from "@/components/winter/SnowEdge";

export default function AuthLayout({ children }: { children: React.ReactNode }) {
  const t = useT();
  return (
    <main className="flex min-h-screen bg-background">
      {}
      <div className="relative hidden w-[46%] shrink-0 overflow-hidden bg-gradient-to-br from-primary-dark via-primary to-orange-500 text-white lg:flex lg:flex-col lg:justify-between lg:px-10 lg:py-7">
        <HangingStars />
        <SnowEdge flip className="pointer-events-none absolute inset-x-0 bottom-0 z-0 h-8 w-full" />

        <Link href="/" className="relative z-10 flex items-center gap-2.5 self-start rounded-2xl bg-white px-3 py-1.5 shadow-[0_3px_0_0_rgba(70,8,8,0.3)]">
          <img src="/brand/rahnamo-mark-tight.png" alt="" className="h-10 w-auto" />
          <span className="text-lg font-bold text-text-primary">Rahnamo</span>
        </Link>

        <div className="relative z-10 flex flex-1 flex-col justify-center py-3">
          <p className="text-2xl font-extrabold leading-tight tracking-tight xl:text-[1.75rem]">
            {t("landing.hero.title")}{" "}
            <span className="text-amber-200">{t("landing.hero.titleAccent")}</span>
          </p>
          <HeroScene className="mx-auto mt-3 w-full max-w-[min(38rem,86vh)]" />
        </div>
        <p className="relative z-10 pb-5 text-center text-sm font-semibold text-white/90">
          {t("newYear.authTagline")}
        </p>
      </div>

      {}
      <div className="relative flex flex-1 flex-col items-center justify-center px-4 pb-8 pt-20 sm:px-6 lg:pb-5 lg:pt-16">
        <LocaleSwitcher className="absolute right-4 top-4 sm:right-6 sm:top-6" />
        <div className="relative w-full max-w-sm" style={{ animation: "landing-reveal 0.5s ease-out both" }}>
          <Image src="/hero/sahna.webp" alt="" width={1500} height={952} unoptimized className="pointer-events-none absolute -top-7 right-0 h-auto w-40 lg:hidden" />
          {children}
        </div>
      </div>
    </main>
  );
}
