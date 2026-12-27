"use client";

import Image from "next/image";
import { Check } from "lucide-react";
import { useT } from "@/lib/i18n";

/* The hero picture: a 3D render (public/hero/sahna.webp) of Rahnamo on a
 * laptop with the finished materials around it. Still on purpose, so
 * it stays calm and light on slow phones. */
export default function HeroScene({ className = "" }: { className?: string }) {
  const t = useT();

  return (
    <div className={`relative ${className}`}>
      <div
        className="pointer-events-none absolute inset-[6%] rounded-full bg-amber-200/25 blur-3xl"
        aria-hidden
      />
      <Image
        src="/hero/sahna.webp"
        alt=""
        width={1500}
        height={947}
        priority
        draggable={false}
        unoptimized
        className="pointer-events-none relative h-auto w-full select-none drop-shadow-[0_22px_26px_rgba(70,8,8,0.35)]"
      />
      <div className="absolute inset-x-0 bottom-[3.5%] flex justify-center">
        <span className="flex items-center gap-1.5 whitespace-nowrap rounded-full border border-border-light bg-white px-3 py-1 text-[0.6875rem] font-semibold text-success shadow-[0_3px_0_0_var(--color-border-light),0_10px_20px_-6px_rgba(5,150,105,0.3)] sm:px-4 sm:py-2 sm:text-sm">
          <Check className="h-3.5 w-3.5 sm:h-4 sm:w-4" />
          {t("landing.hero.chipReady")}
        </span>
      </div>
    </div>
  );
}
