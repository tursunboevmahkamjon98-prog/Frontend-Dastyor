"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { ChevronRight, Clock, Sparkles, Gift, ArrowRight } from "lucide-react";
import { materialsApi, billingApi, SearchResultItem, PromoBanner } from "@/lib/api";
import { CREATABLE_TYPES, MATERIAL_TYPE_LABEL_KEY } from "@/lib/material-types";
import { useT } from "@/lib/i18n";
import Art3D from "@/components/Art3D";
import SnowCorner from "@/components/winter/SnowCorner";
import NewYearGreeting from "@/components/winter/NewYearGreeting";
import GiftBow from "@/components/winter/GiftBow";

export default function DashboardHome() {
  const t = useT();
  const [recent, setRecent] = useState<SearchResultItem[]>([]);
  const [banner, setBanner] = useState<PromoBanner | null>(null);

  useEffect(() => {
    materialsApi
      .search("")
      .then((items) => setRecent(items.filter((i) => i.type !== "igra").slice(0, 4)))
      .catch(() => {});
    billingApi.promoBanner().then(setBanner).catch(() => {});
  }, []);

  return (
    <div className="mx-auto max-w-3xl px-4 pt-1 sm:px-6 lg:max-w-6xl lg:px-8 lg:pt-8">
      {/* lg:pr-14 keeps the card clear of the notification bell in the corner */}
      <div className="pt-14 lg:pr-14 lg:pt-0">
        <NewYearGreeting />
      </div>
      {}
      <div className="mb-8">
        <h2 className="mb-3 flex items-center gap-1.5 text-xs font-semibold uppercase tracking-wide text-text-tertiary">
          <Sparkles className="h-3.5 w-3.5" />
          {t("home.quickCreate")}
        </h2>
        <div className="grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-6">
          {CREATABLE_TYPES.map((type) => {
            const label = t(MATERIAL_TYPE_LABEL_KEY[type]);
            return (
              <Link
                key={type}
                href={`/dashboard/create?type=${type}`}
                className="group relative rounded-2xl border border-border-light bg-white p-4 shadow-[0_3px_0_0_var(--color-border-light),0_12px_24px_-10px_rgba(0,0,0,0.06)] transition hover:-translate-y-1 hover:border-primary/25 hover:shadow-[0_4px_0_0_var(--color-primary-50),0_16px_28px_-10px_rgba(220,38,38,0.18)]"
              >
                <SnowCorner className="pointer-events-none absolute -top-2 -left-1 h-5 w-9" />
                <Art3D name={type} size={72} className="mb-2 transition duration-200 group-hover:scale-110" />
                <p className="font-semibold text-text-primary">{label}</p>
              </Link>
            );
          })}
          <a
            href="https://zehn.rahnamo.tj/"
            className="group relative rounded-2xl border border-border-light bg-white p-4 shadow-[0_3px_0_0_var(--color-border-light),0_12px_24px_-10px_rgba(0,0,0,0.06)] transition hover:-translate-y-1 hover:border-primary/25 hover:shadow-[0_4px_0_0_var(--color-primary-50),0_16px_28px_-10px_rgba(220,38,38,0.18)]"
          >
            <SnowCorner className="pointer-events-none absolute -top-2 -left-1 h-5 w-9" />
            <Art3D name="igra" size={72} className="mb-2 transition duration-200 group-hover:scale-110" />
            <p className="font-semibold text-text-primary">{t("landing.feature.igra.title")}</p>
          </a>
        </div>

        {}
        <Link
          href="/dashboard/create?type=all"
          className="group relative mt-3 flex items-center gap-4 overflow-hidden rounded-2xl bg-gradient-to-br from-primary-light via-primary to-primary-dark p-5 text-white shadow-[0_4px_0_0_var(--color-primary-dark),0_16px_32px_-10px_rgba(220,38,38,0.4)] transition-all duration-150 hover:-translate-y-0.5 hover:shadow-[0_5px_0_0_var(--color-primary-dark),0_20px_36px_-10px_rgba(220,38,38,0.45)]"
        >
          <div className="pointer-events-none absolute -right-10 -top-10 h-32 w-32 rounded-full bg-white/10 blur-2xl" aria-hidden />
          {/* New Year: wrapped like a gift, a gold ribbon with a bow. */}
          <div className="pointer-events-none absolute inset-y-0 right-16 w-3 bg-gradient-to-b from-amber-200 via-amber-400 to-amber-500 shadow-[0_0_0_1px_rgba(180,83,9,0.25)]" aria-hidden />
          <GiftBow className="absolute -top-1 right-[46px] w-[52px]" />
          <SnowCorner className="pointer-events-none absolute -top-2.5 -left-1 h-6 w-11" />
          <Art3D name="step3" size={72} className="relative -my-3 drop-shadow-[0_8px_10px_rgba(70,8,8,0.4)]" />
          <div className="relative flex-1">
            <h3 className="font-semibold">{t("home.allInOne")}</h3>
            <p className="text-sm text-white/80">{t("home.allInOneDesc")}</p>
          </div>
          <ChevronRight className="relative h-5 w-5 shrink-0 text-white/70 transition group-hover:translate-x-0.5" />
        </Link>
      </div>

      {}
      <div>
        <h2 className="mb-3 flex items-center gap-1.5 text-xs font-semibold uppercase tracking-wide text-text-tertiary">
          <Clock className="h-3.5 w-3.5" />
          {t("home.recent")}
        </h2>
        {recent.length > 0 ? (
          <div className="grid grid-cols-1 gap-2 sm:grid-cols-2 lg:grid-cols-4">
            {recent.map((item) => {
              return (
                <Link
                  key={`${item.type}-${item.id}`}
                  href={item.type === "prezentatsiya" ? `/dashboard/presentations/${item.id}/edit` : `/dashboard/materials/${item.type}/${item.id}`}
                  className="relative flex items-center gap-3 rounded-2xl border border-border-light bg-white p-3 shadow-[0_2px_0_0_var(--color-border-light)] transition hover:-translate-y-0.5 hover:border-primary/25 hover:shadow-[0_3px_0_0_var(--color-primary-50),0_10px_20px_-8px_rgba(220,38,38,0.15)]"
                >
                  <SnowCorner className="pointer-events-none absolute -top-2 -left-1 h-5 w-9" />
                  <Art3D name={item.type} size={44} />
                  <div className="min-w-0 flex-1">
                    <p className="truncate text-sm font-medium text-text-primary">{item.title}</p>
                    <p className="truncate text-xs text-text-tertiary">
                      {t(MATERIAL_TYPE_LABEL_KEY[item.type])} • {item.subject}
                    </p>
                  </div>
                </Link>
              );
            })}
          </div>
        ) : (
          <div className="rounded-2xl border border-dashed border-border-light bg-white/60 p-5 text-center text-sm text-text-tertiary">
            {t("home.recent")}
          </div>
        )}
      </div>

      {}
      {banner?.enabled && (
        <div className="mt-8">
          <h2 className="mb-3 flex items-center gap-1.5 text-xs font-semibold uppercase tracking-wide text-text-tertiary">
            <Gift className="h-3.5 w-3.5" />
            {t("home.bonuses")}
          </h2>
          <div className="relative rounded-2xl border border-border-light bg-white p-5 shadow-[0_3px_0_0_var(--color-border-light),0_12px_24px_-10px_rgba(0,0,0,0.06)]">
            <SnowCorner className="pointer-events-none absolute -top-2.5 -left-1 h-6 w-11" />
            <h3 className="font-semibold text-text-primary">{banner.title}</h3>
            {banner.subtitle && <p className="mt-1 text-sm text-text-secondary">{banner.subtitle}</p>}
            {banner.button_text && (
              <span className="mt-3 inline-flex items-center gap-1.5 rounded-xl bg-primary px-4 py-2 text-sm font-semibold text-white">
                {banner.button_text}
                <ArrowRight className="h-4 w-4" />
              </span>
            )}
          </div>
        </div>
      )}
      <div className="h-8" />
    </div>
  );
}
