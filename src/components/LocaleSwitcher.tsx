"use client";

import { useLocale } from "@/lib/i18n";
import { LOCALES } from "@/lib/messages";




export default function LocaleSwitcher({ className = "", compact = false }: {
  className?: string;
  /** Two-letter codes until there is room for the full names. */
  compact?: boolean;
}) {
  const { locale, setLocale } = useLocale();

  return (
    <div
      className={`inline-flex shrink-0 rounded-full border border-border-light bg-white/75 p-1 shadow-[inset_0_1px_0_rgba(255,255,255,0.9)] ${className}`}
      role="group"
      aria-label="Language"
    >
      {LOCALES.map(({ code, label, short }) => {
        const active = locale === code;
        return (
          <button
            key={code}
            type="button"
            onClick={() => setLocale(code)}
            aria-pressed={active}
            aria-label={label}
            className={`rounded-full px-2.5 py-1.5 text-xs font-medium transition sm:px-3 ${
              active
                ? "bg-primary-50 font-semibold text-primary"
                : "text-text-tertiary hover:text-text-primary"
            }`}
          >
            {}
            <span className={compact ? "min-[90rem]:hidden" : "sm:hidden"}>{short}</span>
            <span className={compact ? "hidden min-[90rem]:inline" : "hidden sm:inline"}>{label}</span>
          </button>
        );
      })}
    </div>
  );
}
