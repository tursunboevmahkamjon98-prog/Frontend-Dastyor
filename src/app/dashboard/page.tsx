"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { ArrowRight, ChevronRight } from "lucide-react";
import { materialsApi, billingApi, SearchResultItem, PromoBanner } from "@/lib/api";
import { CREATABLE_TYPES, MATERIAL_TYPE_LABEL_KEY, SUBJECT_LABEL_KEYS } from "@/lib/material-types";
import { useLocale } from "@/lib/i18n";
import { useAuth } from "@/lib/auth-context";
import type { Locale } from "@/lib/messages";
import Art3D from "@/components/Art3D";
import PageHeader from "@/components/dashboard/PageHeader";
import TypeIcon from "@/components/dashboard/TypeIcon";

const TEXT: Record<Locale, { prompt: string; week: string; weekDesc: string; all: string; empty: string }> = {
  tg: {
    prompt: "Имрӯз барои кадом дарс мавод тайёр мекунем?",
    week: "Мавод барои як ҳафта", weekDesc: "То 6 мавзӯъро нависед, ҳамааш якбора тайёр мешавад.",
    all: "Ҳама маводҳо", empty: "Ҳоло мавод нест. Аввалинашро созед.",
  },
  ru: {
    prompt: "К какому уроку готовимся сегодня?",
    week: "Материалы на неделю", weekDesc: "Впишите до 6 тем, всё будет готово за один раз.",
    all: "Все материалы", empty: "Материалов пока нет. Создайте первый.",
  },
  en: {
    prompt: "Which lesson are we preparing today?",
    week: "Materials for a week", weekDesc: "Enter up to 6 topics and get everything at once.",
    all: "All materials", empty: "No materials yet. Create the first one.",
  },
};

const TILE =
  "flex items-center gap-3 rounded-xl border border-border-light bg-white px-3.5 py-3 text-sm font-medium leading-tight text-text-primary max-sm:gap-2 max-sm:px-2 max-sm:text-[13px] max-sm:[&>img]:h-9 max-sm:[&>img]:w-9 transition hover:border-text-tertiary";

export default function DashboardHome() {
  const { t, locale } = useLocale();
  const text = TEXT[locale];
  const { user } = useAuth();
  const [recent, setRecent] = useState<SearchResultItem[] | null>(null);
  const [banner, setBanner] = useState<PromoBanner | null>(null);

  useEffect(() => {
    materialsApi
      .search("")
      .then((items) => setRecent(items.filter((i) => i.type !== "igra").slice(0, 6)))
      .catch(() => setRecent([]));
    billingApi.promoBanner().then(setBanner).catch(() => {});
  }, []);

  return (
    <div className="mx-auto max-w-5xl px-4 pt-6 sm:px-6 lg:px-8">
      <PageHeader title={user?.full_name ?? ""} subtitle={text.prompt} />

      <section className="mb-7">
        <h2 className="mb-2.5 text-sm font-semibold text-text-primary">{t("home.pickType")}</h2>
        <div className="grid grid-cols-2 gap-2.5 lg:grid-cols-3">
          {CREATABLE_TYPES.map((type) => (
            <Link key={type} href={`/dashboard/create?type=${type}`} className={TILE}>
              <TypeIcon type={type} />
              <span className="flex-1">{t(MATERIAL_TYPE_LABEL_KEY[type])}</span>
              <ChevronRight className="h-4 w-4 text-text-tertiary max-sm:hidden" />
            </Link>
          ))}
          <a href="https://zehn.rahnamo.tj/" className={TILE}>
            <TypeIcon type="igra" />
            <span className="flex-1">{t("landing.feature.igra.title")}</span>
            <ChevronRight className="h-4 w-4 text-text-tertiary max-sm:hidden" />
          </a>
        </div>
        <Link href="/dashboard/create?type=all&mode=week"
          className="mt-2.5 flex items-center gap-3 rounded-xl border border-border-light bg-white px-3.5 py-3 transition hover:border-text-tertiary">
          <Art3D name="step3" size={48} />
          <span className="min-w-0 flex-1">
            <span className="block text-sm font-medium text-text-primary">{text.week}</span>
            <span className="block text-xs text-text-secondary">{text.weekDesc}</span>
          </span>
          <ChevronRight className="h-4 w-4 text-text-tertiary max-sm:hidden" />
        </Link>
      </section>

      <section>
        <div className="mb-2.5 flex items-baseline justify-between">
          <h2 className="text-sm font-semibold text-text-primary">{t("home.recent")}</h2>
          <Link href="/dashboard/materials" className="text-sm font-medium text-primary hover:underline">{text.all}</Link>
        </div>
        {recent === null ? (
          <p className="rounded-xl border border-border-light bg-white p-5 text-sm text-text-tertiary">{t("common.loading")}</p>
        ) : recent.length === 0 ? (
          <p className="rounded-xl border border-border-light bg-white p-5 text-sm text-text-secondary">{text.empty}</p>
        ) : (
          <ul className="divide-y divide-border-light overflow-hidden rounded-xl border border-border-light bg-white">
            {recent.map((item) => (
              <li key={`${item.type}-${item.id}`}>
                <Link
                  href={item.type === "prezentatsiya" ? `/dashboard/presentations/${item.id}/edit` : `/dashboard/materials/${item.type}/${item.id}`}
                  className="flex items-center gap-3 px-3.5 py-2.5 transition hover:bg-surface-muted"
                >
                  <TypeIcon type={item.type} small />
                  <span className="min-w-0 flex-1">
                    <span className="block truncate text-sm font-medium text-text-primary">{item.title}</span>
                    <span className="block truncate text-xs text-text-secondary">
                      {t(MATERIAL_TYPE_LABEL_KEY[item.type])}, {SUBJECT_LABEL_KEYS[item.subject] ? t(SUBJECT_LABEL_KEYS[item.subject]) : item.subject}
                    </span>
                  </span>
                  <time className="shrink-0 text-xs text-text-tertiary">{new Date(item.created_at).toLocaleDateString("ru-RU")}</time>
                </Link>
              </li>
            ))}
          </ul>
        )}
      </section>

      {banner?.enabled && (
        <section className="mt-7 rounded-xl border border-border-light bg-white p-4">
          <h2 className="text-sm font-semibold text-text-primary">{banner.title}</h2>
          {banner.subtitle && <p className="mt-1 text-sm text-text-secondary">{banner.subtitle}</p>}
          {banner.button_text && (
            <span className="mt-3 inline-flex items-center gap-1.5 rounded-lg bg-primary px-4 py-2 text-sm font-semibold text-white">
              {banner.button_text}
              <ArrowRight className="h-4 w-4" />
            </span>
          )}
        </section>
      )}
      <div className="h-8" />
    </div>
  );
}
