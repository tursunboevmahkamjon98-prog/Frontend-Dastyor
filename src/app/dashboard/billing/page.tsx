"use client";

import Link from "next/link";
import { ArrowLeft, Wallet } from "lucide-react";
import { useT } from "@/lib/i18n";

// The real top-up flow (bank transfer + receipt review) is built and still
// lives in git history -- this placeholder is deliberately in front of it
// until payment actually goes live. See limits.py's DAILY_FREE_LIMIT for
// the free-tier cap that replaced metered billing in the meantime.
export default function BillingPage() {
  const t = useT();

  return (
    <main className="mx-auto max-w-xl px-4 py-6 sm:px-6 lg:py-10">
      <div className="mb-7 flex items-center gap-3">
        <Link href="/dashboard/profile" aria-label={t("common.back")} className="grid h-10 w-10 place-items-center rounded-2xl border border-border-light bg-white text-text-secondary shadow-[0_2px_0_0_var(--color-border-light)] transition-all duration-150 hover:-translate-y-0.5">
          <ArrowLeft size={18} />
        </Link>
        <div>
          <p className="text-sm font-semibold text-text-primary">{t("billing.title")}</p>
          <p className="text-xs text-text-tertiary">{t("billing.subtitle")}</p>
        </div>
      </div>

      <div className="flex flex-col items-center gap-4 rounded-[28px] border border-border-light bg-white px-6 py-16 text-center shadow-[0_3px_0_0_var(--color-border-light),0_18px_36px_-14px_rgba(0,0,0,0.08)]">
        <div className="grid h-14 w-14 place-items-center rounded-2xl bg-primary-50 text-primary">
          <Wallet size={26} />
        </div>
        <p className="text-base font-semibold text-text-primary">{t("billing.comingSoon")}</p>
      </div>
    </main>
  );
}
