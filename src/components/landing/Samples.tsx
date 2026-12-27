"use client";

import Reveal from "@/components/Reveal";
import SamplesGallery from "@/components/SamplesGallery";
import { useT } from "@/lib/i18n";

export default function Samples() {
  const t = useT();

  return (
    <section id="samples" className="mx-auto w-full max-w-6xl scroll-mt-24 px-4 pb-16 sm:px-6 sm:pb-24">
      <Reveal className="mx-auto mb-7 max-w-xl text-center">
        <h2 className="text-2xl font-bold text-text-primary sm:text-3xl">{t("landing.samples.title")}</h2>
        <p className="mt-3 text-text-secondary">
          {t("landing.samples.subtitle")}
        </p>
      </Reveal>
      <Reveal>
        <SamplesGallery />
      </Reveal>
    </section>
  );
}
