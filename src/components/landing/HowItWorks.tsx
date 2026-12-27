"use client";

import Art3D from "@/components/Art3D";
import Reveal from "@/components/Reveal";
import { useT } from "@/lib/i18n";
import Bulb from "@/components/winter/Bulb";
import { STEPS } from "./constants";

/* Deliberately not another row of white cards — everything above and below
 * this section already is one. A plain connected line + nodes reads as a
 * journey instead of three more boxes. */
export default function HowItWorks() {
  const t = useT();

  return (
    <section id="how" className="mx-auto w-full max-w-5xl px-4 pb-16 sm:px-6 sm:pb-24">
      <Reveal className="mx-auto mb-14 max-w-xl text-center">
        <h2 className="text-2xl font-bold text-text-primary sm:text-3xl">{t("landing.how.title")}</h2>
        <p className="mt-3 text-text-secondary">{t("landing.how.subtitle")}</p>
      </Reveal>
      <div className="relative">
        <div
          className="pointer-events-none absolute left-[16%] right-[16%] top-[179px] hidden h-0.5 bg-gradient-to-r from-primary/15 via-primary to-primary/15 md:block"
          aria-hidden
        />
        {/* New Year: small lights strung along the connecting line. */}
        <div className="winter-motion pointer-events-none absolute left-[16%] right-[16%] top-[178px] hidden justify-between px-10 md:flex" aria-hidden>
          {Array.from({ length: 14 }, (_, i) => (
            <Bulb key={i} i={i} height={22} />
          ))}
        </div>
        <div className="relative grid grid-cols-1 gap-10 md:grid-cols-3">
          {STEPS.map((step, i) => (
            <Reveal key={step.n} delay={i * 140} className="flex flex-col items-center text-center">
              <Art3D name={step.art} size={136} className="mb-4 drop-shadow-[0_12px_14px_rgba(41,19,21,0.16)]" />
              <div className="relative z-10 mb-5 flex h-14 w-14 items-center justify-center rounded-full bg-gradient-to-b from-primary-light to-primary text-white shadow-[0_4px_0_0_var(--color-primary-dark),0_12px_22px_-6px_rgba(220,38,38,0.45)]">
                <span className="text-xl font-extrabold">{i + 1}</span>
              </div>
              <h3 className="mb-2 font-semibold text-text-primary">{t(step.title)}</h3>
              <p className="max-w-[16rem] text-sm leading-relaxed text-text-secondary">{t(step.desc)}</p>
            </Reveal>
          ))}
        </div>
      </div>
    </section>
  );
}
