"use client";

import { useEffect, useRef, type ReactNode } from "react";
import { AlertCircle, CheckCircle2, ChevronLeft, ChevronRight, Loader2, Search, X } from "lucide-react";

export const PAGE_SIZE = 50;

export const FIELD =
  "w-full rounded-lg border border-border bg-white px-3 py-2 text-sm text-text-primary outline-none transition placeholder:text-text-tertiary focus:border-primary focus:ring-2 focus:ring-primary/15";
export const BUTTON =
  "inline-flex items-center justify-center gap-1.5 whitespace-nowrap rounded-lg border border-border bg-white px-3 py-2 text-sm font-medium text-text-primary transition hover:bg-surface-muted disabled:pointer-events-none disabled:opacity-50";
export const DANGER =
  "inline-flex items-center justify-center gap-1.5 whitespace-nowrap rounded-lg border border-red-200 bg-white px-3 py-2 text-sm font-medium text-red-700 transition hover:bg-red-50 disabled:pointer-events-none disabled:opacity-50";
export const PRIMARY =
  "inline-flex items-center justify-center gap-1.5 whitespace-nowrap rounded-lg px-4 py-2 text-sm font-semibold btn-3d disabled:pointer-events-none disabled:opacity-50";

export type Message = { ok: boolean; text: string } | null;

export function AdminPage({ title, subtitle, action, children }: {
  title: string; subtitle?: ReactNode; action?: ReactNode; children: ReactNode;
}) {
  return (
    <div className="mx-auto max-w-6xl px-4 pt-5 sm:px-6 lg:pt-6">
      <header className="mb-4 flex flex-wrap items-center justify-between gap-3">
        <div className="min-w-0">
          <h1 className="text-xl font-semibold tracking-tight text-text-primary sm:text-2xl">{title}</h1>
          {subtitle && <p className="mt-0.5 text-sm text-text-secondary">{subtitle}</p>}
        </div>
        {action}
      </header>
      {children}
    </div>
  );
}

export function Panel({ title, children, className = "" }: { title?: string; children: ReactNode; className?: string }) {
  return (
    <section className={`rounded-xl border border-border-light bg-white ${className}`}>
      {title && <h2 className="border-b border-border-light px-4 py-3 text-sm font-semibold text-text-primary">{title}</h2>}
      {children}
    </section>
  );
}

export function MessageLine({ message }: { message: Message }) {
  if (!message) return null;
  const Icon = message.ok ? CheckCircle2 : AlertCircle;
  return (
    <p role={message.ok ? "status" : "alert"}
      className={`mb-3 flex items-start gap-2 rounded-lg px-3 py-2.5 text-sm ${message.ok ? "bg-emerald-50 text-emerald-800" : "bg-red-50 text-red-800"}`}>
      <Icon className="mt-0.5 h-4 w-4 shrink-0" />
      <span className="min-w-0 break-words">{message.text}</span>
    </p>
  );
}

export function SearchField({ value, onChange, placeholder }: { value: string; onChange: (v: string) => void; placeholder: string }) {
  return (
    <div className="relative min-w-0 flex-1 basis-56">
      <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-text-tertiary" />
      <input type="search" value={value} onChange={(e) => onChange(e.target.value)} placeholder={placeholder} aria-label={placeholder}
        className={`${FIELD} pl-9`} />
    </div>
  );
}

/** One of several views of the same list. */
export function Tabs<T extends string>({ value, options, onChange }: {
  value: T; options: { value: T; label: string }[]; onChange: (v: T) => void;
}) {
  return (
    <div className="flex max-w-full gap-1 overflow-x-auto rounded-lg bg-surface-muted p-1">
      {options.map((o) => (
        <button key={o.value} type="button" aria-pressed={o.value === value} onClick={() => onChange(o.value)}
          className={`whitespace-nowrap rounded-md px-3 py-1.5 text-sm transition ${
            o.value === value ? "bg-white font-semibold text-text-primary shadow-sm" : "font-medium text-text-secondary hover:text-text-primary"}`}>
          {o.label}
        </button>
      ))}
    </div>
  );
}

export function Pager({ offset, total, onChange, size = PAGE_SIZE }: {
  offset: number; total: number; onChange: (offset: number) => void; size?: number;
}) {
  if (total <= size) return null;
  return (
    <div className="flex items-center justify-between gap-3 border-t border-border-light px-4 py-2.5 text-sm text-text-secondary">
      <span>{offset + 1}–{Math.min(offset + size, total)} из {total}</span>
      <span className="flex gap-1.5">
        <button type="button" aria-label="Предыдущая страница" disabled={offset === 0} onClick={() => onChange(Math.max(offset - size, 0))} className={`${BUTTON} px-2`}>
          <ChevronLeft className="h-4 w-4" />
        </button>
        <button type="button" aria-label="Следующая страница" disabled={offset + size >= total} onClick={() => onChange(offset + size)} className={`${BUTTON} px-2`}>
          <ChevronRight className="h-4 w-4" />
        </button>
      </span>
    </div>
  );
}

export function ListState({ loading, empty }: { loading: boolean; empty: string }) {
  return (
    <p className="flex items-center justify-center gap-2 px-4 py-10 text-sm text-text-tertiary">
      {loading ? <><Loader2 className="h-4 w-4 animate-spin" /> Загрузка…</> : empty}
    </p>
  );
}

export function Badge({ children, tone = "grey" }: { children: ReactNode; tone?: "grey" | "red" | "amber" | "green" }) {
  const look = {
    grey: "bg-surface-muted text-text-secondary", red: "bg-primary-50 text-primary-dark",
    amber: "bg-amber-50 text-amber-800", green: "bg-emerald-50 text-emerald-800",
  }[tone];
  return <span className={`inline-block whitespace-nowrap rounded-md px-2 py-0.5 text-xs font-medium ${look}`}>{children}</span>;
}

/** The browser's own dialog element: focus, Escape and the backdrop come with it. */
export function Dialog({ title, onClose, children, side = false }: {
  title: ReactNode; onClose: () => void; children: ReactNode; side?: boolean;
}) {
  const ref = useRef<HTMLDialogElement>(null);
  useEffect(() => {
    const el = ref.current;
    if (el && !el.open) el.showModal();
  }, []);
  return (
    <dialog ref={ref} onClose={onClose} onClick={(e) => { if (e.target === ref.current) ref.current.close(); }}
      className={`fixed bg-white p-0 text-text-primary shadow-2xl backdrop:bg-black/40 ${
        side
          ? "inset-y-0 left-auto right-0 m-0 h-dvh max-h-none w-full max-w-md"
          : "inset-0 m-auto h-fit max-h-[90dvh] w-[calc(100%-2rem)] max-w-lg rounded-xl"}`}>
      <div className="sticky top-0 z-10 flex items-center justify-between gap-3 border-b border-border-light bg-white px-5 py-3">
        <h2 className="min-w-0 truncate text-base font-semibold">{title}</h2>
        <button type="button" onClick={() => ref.current?.close()} aria-label="Закрыть"
          className="grid h-9 w-9 shrink-0 place-items-center rounded-lg text-text-secondary transition hover:bg-surface-muted">
          <X className="h-5 w-5" />
        </button>
      </div>
      <div className="p-5">{children}</div>
    </dialog>
  );
}

export function Confirm({ title, text, action, busy, onConfirm, onClose }: {
  title: string; text: string; action: string; busy: boolean; onConfirm: () => void; onClose: () => void;
}) {
  return (
    <Dialog title={title} onClose={onClose}>
      <p className="text-sm text-text-secondary">{text}</p>
      <div className="mt-5 flex flex-wrap justify-end gap-2">
        <button type="button" onClick={onClose} className={BUTTON}>Отмена</button>
        <button type="button" onClick={onConfirm} disabled={busy} className={PRIMARY}>
          {busy && <Loader2 className="h-4 w-4 animate-spin" />}{action}
        </button>
      </div>
    </Dialog>
  );
}
