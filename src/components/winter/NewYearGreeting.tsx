"use client";

import Link from "next/link";
import { ArrowRight } from "lucide-react";
import { useT } from "@/lib/i18n";
import NyArt from "./NyArt";

/* The dashboard's New Year card: a deep-red evening sky with twinkling gold
 * stars and a lit fir tree, a greeting and the days left until New Year,
 * with a shortcut to make a holiday lesson. After 31 December it just says
 * "Happy New Year". */
const STARS = [
  { top: "18%", left: "6%", s: 3 }, { top: "62%", left: "12%", s: 2 }, { top: "30%", left: "38%", s: 2 },
  { top: "14%", left: "52%", s: 3 }, { top: "70%", left: "46%", s: 2 }, { top: "24%", left: "66%", s: 2 },
  { top: "58%", left: "60%", s: 3 }, { top: "12%", left: "78%", s: 2 },
] as const;

function daysUntilNewYear(now: Date) {
  const next = new Date(now.getFullYear() + 1, 0, 1);
  return Math.ceil((next.getTime() - now.getTime()) / 86_400_000);
}

export default function NewYearGreeting() {
  const t = useT();
  const now = new Date();
  const days = daysUntilNewYear(now);
  // From 1 January (days ≈ 365) the countdown would point at next year.
  const isHoliday = days > 300;
  const year = isHoliday ? now.getFullYear() : now.getFullYear() + 1;

  return (
    <div className="relative mb-6 overflow-hidden rounded-2xl bg-gradient-to-br from-[#5b0f14] via-[#8f1720] to-primary-dark p-5 text-white shadow-[0_16px_32px_-14px_rgba(91,15,20,0.6)] sm:p-6">
      <div aria-hidden className="winter-motion pointer-events-none absolute inset-0">
        {STARS.map((st, i) => (
          <span
            key={i}
            className="absolute rounded-full bg-amber-200"
            style={{
              top: st.top, left: st.left, width: st.s, height: st.s,
              animation: `tree-light ${2 + (i % 3) * 0.7}s ease-in-out ${-i * 0.5}s infinite`,
            }}
          />
        ))}
        <NyArt name="archa" className="absolute bottom-1 right-3 h-[62%] w-auto drop-shadow-[0_10px_14px_rgba(0,0,0,0.35)] sm:right-10 sm:h-[92%]" />
      </div>

      <div className="relative max-w-[70%] sm:max-w-[75%]">
        <h3 className="text-xl font-extrabold sm:text-2xl">{t("newYear.title").replace("{year}", String(year))}</h3>
        <p className="mt-1 text-sm text-white/80" suppressHydrationWarning>
          {isHoliday ? t("newYear.subtitleHoliday") : t("newYear.subtitle").replace("{n}", String(days))}
        </p>
        <Link
          href="/dashboard/create"
          className="mt-4 inline-flex items-center gap-1.5 rounded-xl btn-3d btn-3d-gold px-4 py-2 text-sm font-semibold"
        >
          {t("newYear.cta")}
          <ArrowRight className="h-4 w-4" />
        </Link>
      </div>
    </div>
  );
}
