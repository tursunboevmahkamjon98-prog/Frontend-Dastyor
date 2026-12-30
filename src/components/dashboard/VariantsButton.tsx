"use client";

import { useRef, useState } from "react";
import { AlertCircle, Download, Layers, Loader2, X } from "lucide-react";
import { useLocale } from "@/lib/i18n";
import { downloadVariants } from "@/lib/teacher-tools-api";
import { TOOLS_TEXT } from "@/lib/teacher-tools-text";

/** "Variants" in the toolbar of a test: 2-4 shuffled print-outs with one key. */
export default function VariantsButton({ content, title, className }: {
  content: Record<string, unknown>; title: string; className?: string;
}) {
  const all = TOOLS_TEXT[useLocale().locale];
  const text = all.variants;
  const dialog = useRef<HTMLDialogElement>(null);
  const [count, setCount] = useState(2);
  const [sheet, setSheet] = useState(true);
  const [busy, setBusy] = useState<"docx" | "pdf" | null>(null);
  const [error, setError] = useState(false);

  async function download(format: "docx" | "pdf") {
    setBusy(format);
    setError(false);
    try {
      const language = typeof content.language === "string" ? content.language : "Русский";
      await downloadVariants({ content, language, count, answer_sheet: sheet, format }, `${title} (${count})`);
    } catch {
      setError(true);
    } finally {
      setBusy(null);
    }
  }

  return (
    <>
      <button type="button" className={className} onClick={() => dialog.current?.showModal()}>
        <Layers className="h-3.5 w-3.5" /> {text.button}
      </button>
      <dialog ref={dialog} aria-labelledby="variants-title" onClick={(e) => { if (e.target === dialog.current) dialog.current?.close(); }}
        className="m-auto w-[min(26rem,calc(100vw-2rem))] rounded-xl border border-border-light bg-white p-0 text-text-primary shadow-xl backdrop:bg-black/40">
        <div className="p-5">
          <div className="mb-3 flex items-start justify-between gap-3">
            <div>
              <h2 id="variants-title" className="text-base font-semibold">{text.title}</h2>
              <p className="mt-0.5 text-sm text-text-secondary">{text.subtitle}</p>
            </div>
            <button type="button" aria-label={all.cancel} onClick={() => dialog.current?.close()}
              className="grid h-8 w-8 shrink-0 place-items-center rounded-md text-text-tertiary hover:bg-surface-muted"><X className="h-4 w-4" /></button>
          </div>
          {error && (
            <p role="alert" className="mb-4 flex items-start gap-2 rounded-lg border border-primary/30 bg-primary-50 px-3 py-2.5 text-sm text-primary-dark">
              <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" />{all.error}
            </p>
          )}
          <p className="mb-1.5 text-sm font-medium">{text.count}</p>
          <div className="mb-4 flex gap-2" role="radiogroup" aria-label={text.count}>
            {[2, 3, 4].map((n) => (
              <button key={n} type="button" role="radio" aria-checked={count === n} onClick={() => setCount(n)}
                className={`h-10 w-12 rounded-lg border text-sm font-semibold ${count === n ? "border-primary bg-primary-50 text-primary-dark" : "border-border text-text-secondary hover:border-text-tertiary"}`}>
                {n}
              </button>
            ))}
          </div>
          <label className="mb-4 flex items-center gap-2 text-sm">
            <input type="checkbox" checked={sheet} onChange={(e) => setSheet(e.target.checked)} className="h-4 w-4 accent-primary" />
            {text.sheet}
          </label>
          <div className="flex items-center gap-2">
            {(["docx", "pdf"] as const).map((f) => (
              <button key={f} type="button" disabled={busy !== null} onClick={() => download(f)} className="inline-flex items-center gap-1.5 rounded-lg border border-border bg-white px-3 py-2 text-sm font-medium text-text-primary transition hover:bg-surface-muted disabled:opacity-50">
                {busy === f ? <Loader2 className="h-4 w-4 animate-spin" /> : <Download className="h-4 w-4" />}{f === "docx" ? "Word" : "PDF"}
              </button>
            ))}
            <span className="ml-auto text-xs text-text-tertiary">{text.free}</span>
          </div>
        </div>
      </dialog>
    </>
  );
}
