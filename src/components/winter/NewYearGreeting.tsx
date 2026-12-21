"use client";

import Link from "next/link";
import { ArrowRight } from "lucide-react";
import { useT } from "@/lib/i18n";

/* The dashboard's New Year card: a deep-red evening sky with twinkling gold
 * stars and a lit fir tree, a greeting and the days left until New Year,
 * with a shortcut to make a holiday lesson. After 31 December it just says
 * "Happy New Year". */
const STARS = [
  { top: "18%", left: "6%", s: 3 }, { top: "62%", left: "12%", s: 2 }, { top: "30%", left: "38%", s: 2 },
  { top: "14%", left: "52%", s: 3 }, { top: "70%", left: "46%", s: 2 }, { top: "24%", left: "66%", s: 2 },
  { top: "58%", left: "60%", s: 3 }, { top: "12%", left: "78%", s: 2 },
] as const;

const TREE_LIGHTS: [number, number, string][] = [
  [50, 30, "#fde68a"], [40, 46, "#fca5a5"], [60, 50, "#fde68a"], [34, 64, "#fde68a"],
  [52, 66, "#fca5a5"], [68, 62, "#fde68a"], [28, 82, "#fca5a5"], [46, 84, "#fde68a"], [72, 82, "#fca5a5"],
];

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
        <svg viewBox="0 0 100 110" className="absolute -bottom-2 right-3 h-[120%] max-h-40 sm:right-8">
          <path d="M50,8 L74,44 L62,44 L84,76 L68,76 L92,104 L8,104 L32,76 L16,76 L38,44 L26,44 Z" fill="#14532d" opacity="0.9" />
          <path d="M26,44 C40,52 60,52 74,44 M16,76 C36,86 64,86 84,76" stroke="#fbbf24" strokeWidth="1" fill="none" strokeDasharray="1.5 3" opacity="0.8" />
          <path d="M50,0 L53,8 L61,8 L55,13 L57,21 L50,16 L43,21 L45,13 L39,8 L47,8 Z" fill="#fbbf24" />
          {TREE_LIGHTS.map(([x, y, c], i) => (
            <circle key={i} cx={x} cy={y} r="2.4" fill={c}
              style={{ animation: `tree-light ${1.8 + (i % 4) * 0.4}s ease-in-out ${-i * 0.3}s infinite` }} />
          ))}
        </svg>
      </div>

      <div className="relative max-w-[70%] sm:max-w-[75%]">
        <h3 className="text-xl font-extrabold sm:text-2xl">{t("newYear.title").replace("{year}", String(year))}</h3>
        <p className="mt-1 text-sm text-white/80" suppressHydrationWarning>
          {isHoliday ? t("newYear.subtitleHoliday") : t("newYear.subtitle").replace("{n}", String(days))}
        </p>
        <Link
          href="/dashboard/create"
          className="mt-4 inline-flex items-center gap-1.5 rounded-xl bg-amber-300 px-4 py-2 text-sm font-semibold text-[#5b0f14] shadow-[0_3px_0_0_#b45309] transition hover:-translate-y-0.5"
        >
          {t("newYear.cta")}
          <ArrowRight className="h-4 w-4" />
        </Link>
      </div>
    </div>
  );
}
