"use client";

import Reveal from "@/components/Reveal";
import LandingFaq from "@/components/LandingFaq";
import { useT } from "@/lib/i18n";
import LineTree from "@/components/winter/LineTree";

export default function Faq() {
  const t = useT();

  return (
    <section id="faq" className="relative mx-auto w-full max-w-4xl px-4 pb-20 sm:px-6 sm:pb-28">
      <LineTree className="absolute -left-48 top-16 hidden w-36 xl:block" />
      <LineTree className="absolute -right-48 top-40 hidden w-32 xl:block" />
      <Reveal className="mx-auto mb-10 max-w-xl text-center">
        <h2 className="text-2xl font-bold text-text-primary sm:text-3xl">{t("landing.faq.title")}</h2>
        <p className="mt-3 text-text-secondary">{t("landing.faq.subtitle")}</p>
      </Reveal>
      <Reveal>
        <LandingFaq />
      </Reveal>
    </section>
  );
}
