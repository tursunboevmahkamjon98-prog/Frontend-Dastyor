"use client";

import { useCallback, useEffect, useState, useSyncExternalStore } from "react";
import { createPortal } from "react-dom";
import Image from "next/image";
import Link from "next/link";
import { ArrowRight, X } from "lucide-react";
import Art3D, { type Art } from "@/components/Art3D";
import { useLocale } from "@/lib/i18n";
import type { MessageKey } from "@/lib/messages";
import { featureDescKey } from "./landing/constants";

export type Sample = {
  id: Extract<Art, "konspekt" | "lektsiya" | "test" | "amaliy" | "prezentatsiya">;
  labelKey: MessageKey;
  pages: number;
  aspect: string;
  /** Stage colour, the type's own accent (dark enough for white text on the left). */
  stage: string;
};

const SAMPLES: Sample[] = [
  { id: "konspekt", labelKey: "type.konspekt", pages: 2, aspect: "595/842", stage: "from-blue-800 via-blue-600 to-sky-400" },
  { id: "lektsiya", labelKey: "type.lektsiya", pages: 2, aspect: "595/842", stage: "from-amber-800 via-amber-600 to-yellow-400" },
  { id: "test", labelKey: "type.test", pages: 3, aspect: "595/842", stage: "from-emerald-900 via-emerald-700 to-emerald-400" },
  { id: "amaliy", labelKey: "type.amaliy", pages: 2, aspect: "595/842", stage: "from-teal-900 via-teal-700 to-teal-400" },
  { id: "prezentatsiya", labelKey: "type.prezentatsiya", pages: 10, aspect: "16/9", stage: "from-pink-800 via-pink-600 to-rose-400" },
];

/* Back to front: the first page is read, the others only show there is more.
 * Sheets run off the bottom edge so the text stays large enough to read. */
const PAGES = [
  "right-[3%] top-16 w-[52%] max-w-[23rem] rotate-[9deg] rounded-lg group-hover:translate-x-2 lg:right-[9%]",
  "right-[12%] top-10 w-[58%] max-w-[25rem] rotate-[4deg] rounded-lg group-hover:translate-x-1 lg:right-[17%]",
  "left-[7%] top-6 w-[72%] max-w-[29rem] -rotate-2 rounded-lg group-hover:-translate-y-2",
] as const;
const SLIDES = [
  "right-[4%] top-[8%] w-[62%] max-w-[27rem] rotate-[5deg] rounded-xl group-hover:-translate-y-1",
  "bottom-[7%] right-[5%] w-[62%] max-w-[26rem] -rotate-3 rounded-xl group-hover:translate-y-1",
  "left-[5%] top-[22%] w-[74%] max-w-[31rem] -rotate-1 rounded-xl group-hover:-translate-y-1",
] as const;

export default function SamplesGallery() {
  const { locale, t } = useLocale();
  const samples = SAMPLES;
  const [open, setOpen] = useState<Sample | null>(null);
  const [selected, setSelected] = useState<Sample>(SAMPLES[0]);
  
  
  
  
  
  
  /* createPortal must not render during SSR — useSyncExternalStore (not a
   * setState-in-effect) is the React-recommended way to flip this only
   * after the client has mounted, matching the pattern Reveal.tsx uses. */
  const mounted = useSyncExternalStore(
    () => () => {},
    () => true,
    () => false
  );

  const close = useCallback(() => setOpen(null), []);

  useEffect(() => {
    if (!open) return;
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") close();
    };
    window.addEventListener("keydown", onKey);
    
    
    const previous = document.body.style.overflow;
    document.body.style.overflow = "hidden";
    return () => {
      window.removeEventListener("keydown", onKey);
      document.body.style.overflow = previous;
    };
  }, [open, close]);

  
  
  const unit = (n: number, id: string) =>
    locale === "ru"
      ? pagesWordRu(n, id)
      : t(id === "prezentatsiya" ? "landing.samples.slides" : "landing.samples.pages");

  return (
    <>
      <div className="-mx-4 flex snap-x gap-2.5 overflow-x-auto px-4 pb-3 pt-1 [scrollbar-width:none] sm:mx-0 sm:grid sm:grid-cols-5 sm:gap-3 sm:overflow-visible sm:px-0">
        {samples.map((sample) => {
          const active = selected.id === sample.id;
          return (
            <button
              key={sample.id}
              type="button"
              onClick={() => setSelected(sample)}
              aria-pressed={active}
              className={`flex w-32 shrink-0 snap-start flex-col items-center gap-1 rounded-3xl border-2 px-2 pb-3 pt-2.5 text-center transition duration-200 sm:w-auto lg:flex-row lg:gap-2.5 lg:px-3 lg:py-2 lg:text-left ${active
                ? "border-primary bg-white shadow-[0_4px_0_0_var(--color-primary),0_18px_30px_-14px_rgba(220,38,38,0.4)]"
                : "border-border-light bg-white shadow-[0_3px_0_0_var(--color-border-light)] hover:-translate-y-0.5 hover:border-primary/30"
              }`}
            >
              <Art3D name={sample.id} size={60} className={`transition duration-200 ${active ? "scale-110" : ""}`} />
              <span className="min-w-0">
                <span className="block text-sm font-bold leading-tight text-text-primary">{t(sample.labelKey)}</span>
                <span className="mt-0.5 block text-xs text-text-secondary">{sample.pages} {unit(sample.pages, sample.id)}</span>
              </span>
            </button>
          );
        })}
      </div>

      <div className={`relative isolate mt-3 grid overflow-hidden rounded-[2rem] bg-gradient-to-br ${selected.stage} shadow-[0_30px_60px_-30px_rgba(41,19,21,0.55)] lg:h-[27rem] [@media(min-width:64rem)_and_(max-height:44rem)]:h-[23rem] lg:grid-cols-[21rem_minmax(0,1fr)]`}>
        <div className="pointer-events-none absolute -right-24 -top-32 -z-10 h-[34rem] w-[34rem] rounded-full bg-white/20 blur-3xl" aria-hidden />

        <div className="flex flex-col justify-center px-6 pt-8 text-white sm:px-10 lg:py-8 lg:pr-0">
          <h3 className="text-3xl font-extrabold tracking-tight sm:text-4xl">{t(selected.labelKey)}</h3>
          <p className="mt-3 max-w-md text-pretty text-base leading-relaxed text-white/90">{t(featureDescKey(selected.id))}</p>
          <div className="mt-6 flex flex-wrap gap-3">
            <Link
              href="/register"
              className="group inline-flex items-center gap-2 rounded-xl bg-white px-5 py-3 text-sm font-bold text-text-primary shadow-[0_4px_0_0_rgba(0,0,0,0.18)] transition hover:-translate-y-0.5 active:translate-y-0.5"
            >
              {t("landing.samples.cta")}
              <ArrowRight className="h-4 w-4 transition group-hover:translate-x-0.5" />
            </Link>
            <button
              type="button"
              onClick={() => setOpen(selected)}
              className="rounded-xl border border-white/50 px-5 py-3 text-sm font-semibold text-white transition first-letter:uppercase hover:bg-white/15"
            >
              {t("landing.samples.viewAll")}
            </button>
          </div>
        </div>

        <button
          key={selected.id}
          type="button"
          onClick={() => setOpen(selected)}
          aria-label={`${t(selected.labelKey)}: ${t("landing.samples.viewAll")}`}
          className="group relative mt-6 block h-80 w-full cursor-zoom-in overflow-hidden sm:h-[26rem] lg:mt-0 lg:h-full"
        >
          {(selected.aspect === "16/9" ? SLIDES : PAGES).slice(3 - Math.min(3, selected.pages)).map((place, i, all) => {
            const page = all.length - i;
            return (
              <span
                key={page}
                className={`absolute overflow-hidden bg-white shadow-[0_24px_50px_-12px_rgba(0,0,0,0.5)] ring-1 ring-black/5 transition duration-300 ${place}`}
                style={{ aspectRatio: selected.aspect }}
              >
                <Image
                  src={`/samples/${selected.id}/${page}.png`}
                  alt={page === 1 ? `${t("landing.samples.exampleAlt")}: ${t(selected.labelKey)}` : ""}
                  fill
                  sizes="(min-width: 640px) 520px, 80vw"
                  className="object-cover"
                />
              </span>
            );
          })}
        </button>
      </div>

      {open && mounted && createPortal(
        <div
          className="fixed inset-0 z-[100] overflow-y-auto overscroll-contain bg-black/75 p-4 backdrop-blur-md sm:p-8"
          onClick={close}
          role="dialog"
          aria-modal="true"
          aria-label={t(open.labelKey)}
        >
          <div className="sticky top-0 z-10 mx-auto mb-4 flex max-w-4xl items-center justify-between gap-3">
            <p className="rounded-full bg-white/95 px-4 py-2 text-sm font-semibold text-text-primary shadow-lg">
              {t(open.labelKey)}
              <span className="ml-2 font-normal text-text-tertiary">
                {open.pages} {unit(open.pages, open.id)}
              </span>
            </p>
            <button
              type="button"
              onClick={close}
              aria-label={t("landing.samples.close")}
              className="flex h-10 w-10 shrink-0 items-center justify-center rounded-full bg-white/95 text-text-secondary shadow-lg transition hover:text-text-primary"
            >
              <X className="h-5 w-5" />
            </button>
          </div>

          {}
          <div
            className="mx-auto flex max-w-4xl flex-col gap-4 pb-4"
            onClick={(e) => e.stopPropagation()}
          >
            {Array.from({ length: open.pages }, (_, i) => (
              <img
                key={i}
                src={`/samples/${open.id}/${i + 1}.png`}
                alt={`${t(open.labelKey)}, ${t("landing.samples.pageAlt")} ${i + 1}`}
                loading="lazy"
                className="w-full rounded-xl bg-white shadow-2xl"
                style={{ aspectRatio: open.aspect }}
              />
            ))}
          </div>
        </div>,
        document.body,
      )}
    </>
  );
}


function pagesWordRu(n: number, id: string) {
  const slide = id === "prezentatsiya";
  const mod10 = n % 10;
  const mod100 = n % 100;
  if (mod10 === 1 && mod100 !== 11) return slide ? "слайд" : "страница";
  if (mod10 >= 2 && mod10 <= 4 && (mod100 < 12 || mod100 > 14)) return slide ? "слайда" : "страницы";
  return slide ? "слайдов" : "страниц";
}
