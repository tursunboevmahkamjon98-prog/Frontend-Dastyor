"use client";

import { useEffect, useMemo, useState } from "react";
import Link from "next/link";
import { FileText, Search, Download, Loader2, BookOpen, ArrowLeft, Eye } from "lucide-react";
import { publicBooksApi, type BookLibraryItem } from "@/lib/book-api";
import { useT } from "@/lib/i18n";
import type { MessageKey } from "@/lib/messages";
import { CLASSES, SUBJECTS, SUBJECT_LABEL_KEYS } from "@/lib/material-types";
import Reveal from "@/components/Reveal";

const FIELD =
  "w-full rounded-xl border border-border bg-white px-4 py-3 text-sm text-text-primary shadow-[inset_0_2px_3px_rgba(0,0,0,0.04)] outline-none transition focus:border-primary focus:ring-4 focus:ring-primary/10";
const SELECT = `${FIELD} appearance-none`;

const ALL = "__all__";

// Mirrors book_library.py's _OTHER_DOC_TYPE_KEYWORDS groups -- lets the
// "other documents" tab be filtered the same way the "books" tab is
// filtered by subject, instead of being one long unsorted list.
const DOC_TYPES: { value: string; labelKey: MessageKey }[] = [
  { value: "guide", labelKey: "resources.doctype.guide" },
  { value: "plan", labelKey: "resources.doctype.plan" },
  { value: "instruction", labelKey: "resources.doctype.instruction" },
  { value: "regulation", labelKey: "resources.doctype.regulation" },
  { value: "standard", labelKey: "resources.doctype.standard" },
  { value: "test", labelKey: "resources.doctype.test" },
  { value: "admin", labelKey: "resources.doctype.admin" },
  { value: "misc", labelKey: "resources.doctype.misc" },
];

// Same set the backend's /public/books/{id}/view route will actually
// serve inline (see materials.py's _VIEWABLE_MEDIA_TYPES) -- kept in sync
// by hand since it's a short, stable list, not worth a round trip to ask.
const VIEWABLE_EXTENSIONS = new Set(["pdf", "txt", "md", "markdown"]);

function formatSize(bytes: number): string {
  const mb = bytes / (1024 * 1024);
  if (mb >= 1) return `${mb.toFixed(1)} MB`;
  return `${Math.max(1, Math.round(bytes / 1024))} KB`;
}

function GradeTile({ label, active, onClick }: { label: string; active: boolean; onClick: () => void }) {
  return (
    <button
      onClick={onClick}
      className={`shrink-0 rounded-full px-4 py-2 text-sm font-semibold transition ${
        active
          ? "bg-primary text-white shadow-[0_3px_0_0_var(--color-primary-dark)]"
          : "border border-border-light bg-white text-text-secondary hover:border-primary/30 hover:text-primary-dark"
      }`}
    >
      {label}
    </button>
  );
}

export default function ResourcesLibrary() {
  const t = useT();
  const [tab, setTab] = useState<"book" | "other">("book");
  const [subject, setSubject] = useState(ALL);
  const [grade, setGrade] = useState(ALL);
  const [docType, setDocType] = useState(ALL);
  const [search, setSearch] = useState("");
  const [books, setBooks] = useState<BookLibraryItem[] | null>(null);
  const [error, setError] = useState(false);
  const [reloadToken, setReloadToken] = useState(0);
  const [brokenCovers, setBrokenCovers] = useState<Record<string, boolean>>({});

  useEffect(() => {
    const controller = new AbortController();
    setBooks(null);
    setError(false);
    // The subject/grade filters only apply to the "book" tab -- "other"
    // documents (laws, plans, templates) aren't tagged to a subject, so a
    // leftover subject filter from the book tab would zero out this list.
    const activeSubject = tab === "book" && subject !== ALL ? subject : undefined;
    const activeGrade = tab === "book" && grade !== ALL ? grade : undefined;
    publicBooksApi
      .list(activeSubject, activeGrade, controller.signal)
      .then(setBooks)
      .catch((err) => {
        if (controller.signal.aborted) return;
        setError(true);
        void err;
      });
    return () => controller.abort();
  }, [tab, subject, grade, reloadToken]);

  const filtered = useMemo(() => {
    if (!books) return [];
    const query = search.trim().toLowerCase();
    return books.filter((book) => {
      if ((book.category ?? "book") !== tab) return false;
      if (tab === "other" && docType !== ALL && book.doc_type !== docType) return false;
      if (query && !book.title.toLowerCase().includes(query)) return false;
      return true;
    });
  }, [books, search, tab, docType]);

  return (
    <section className="mx-auto w-full max-w-6xl flex-1 px-4 py-10 sm:px-6 sm:py-14">
      <Link
        href="/"
        className="mb-6 inline-flex items-center gap-2 text-sm text-text-secondary hover:text-primary"
      >
        <ArrowLeft className="h-4 w-4" />
        {t("common.back")}
      </Link>

      <Reveal className="mx-auto mb-8 max-w-xl text-center">
        <h1 className="text-2xl font-bold text-text-primary sm:text-3xl">{t("resources.title")}</h1>
        <p className="mt-3 text-text-secondary">{t("resources.subtitle")}</p>
      </Reveal>

      <Reveal className="mb-6 flex justify-center">
        <div className="inline-flex rounded-full border border-border-light bg-white p-1 shadow-[inset_0_1px_0_rgba(255,255,255,0.9)]">
          <button
            onClick={() => setTab("book")}
            className={`rounded-full px-4 py-2 text-sm font-semibold transition ${
              tab === "book" ? "bg-primary text-white shadow-[0_3px_0_0_var(--color-primary-dark)]" : "text-text-secondary hover:text-primary-dark"
            }`}
          >
            {t("resources.tab.books")}
          </button>
          <button
            onClick={() => setTab("other")}
            className={`rounded-full px-4 py-2 text-sm font-semibold transition ${
              tab === "other" ? "bg-primary text-white shadow-[0_3px_0_0_var(--color-primary-dark)]" : "text-text-secondary hover:text-primary-dark"
            }`}
          >
            {t("resources.tab.other")}
          </button>
        </div>
      </Reveal>

      {tab === "book" && (
        <Reveal className="mb-5 -mx-4 flex gap-2 overflow-x-auto px-4 pb-1 sm:mx-0 sm:flex-wrap sm:justify-center sm:px-0">
          <GradeTile label={t("resources.filter.grade.all")} active={grade === ALL} onClick={() => setGrade(ALL)} />
          {CLASSES.map((c, i) => (
            <GradeTile key={c} label={String(i + 1)} active={grade === c} onClick={() => setGrade(c)} />
          ))}
        </Reveal>
      )}

      <Reveal className="mb-8 grid grid-cols-1 gap-3 sm:grid-cols-[1fr_auto]">
        <div className="relative">
          <Search className="pointer-events-none absolute left-3.5 top-1/2 h-4 w-4 -translate-y-1/2 text-text-tertiary" />
          <input
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder={t("resources.search.placeholder")}
            className={`${FIELD} pl-10`}
          />
        </div>
        {tab === "book" ? (
          <select value={subject} onChange={(e) => setSubject(e.target.value)} className={SELECT}>
            <option value={ALL}>{t("resources.filter.subject.all")}</option>
            {SUBJECTS.map((s) => (
              <option key={s} value={s}>{SUBJECT_LABEL_KEYS[s] ? t(SUBJECT_LABEL_KEYS[s]) : s}</option>
            ))}
          </select>
        ) : (
          <select value={docType} onChange={(e) => setDocType(e.target.value)} className={SELECT}>
            <option value={ALL}>{t("resources.filter.doctype.all")}</option>
            {DOC_TYPES.map((d) => (
              <option key={d.value} value={d.value}>{t(d.labelKey)}</option>
            ))}
          </select>
        )}
      </Reveal>

      {books === null && !error && (
        <div className="flex flex-col items-center gap-3 py-16 text-text-secondary">
          <Loader2 className="h-6 w-6 animate-spin text-primary" />
          <p>{t("resources.loading")}</p>
        </div>
      )}

      {error && (
        <div className="flex flex-col items-center gap-3 py-16 text-text-secondary">
          <p>{t("resources.error")}</p>
          <button
            onClick={() => setReloadToken((n) => n + 1)}
            className="rounded-full bg-primary px-5 py-2 text-sm font-semibold text-white shadow-[0_3px_0_0_var(--color-primary-dark)] transition hover:-translate-y-0.5"
          >
            {t("resources.retry")}
          </button>
        </div>
      )}

      {books !== null && !error && (
        <>
          <p className="mb-4 text-sm text-text-tertiary">
            {t("resources.count").replace("{n}", String(filtered.length))}
          </p>

          {filtered.length === 0 ? (
            <div className="flex flex-col items-center gap-3 py-16 text-text-secondary">
              <BookOpen className="h-8 w-8 text-text-tertiary" />
              <p>{t("resources.empty")}</p>
            </div>
          ) : (
            <div className="grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-4 xl:grid-cols-5">
              {filtered.map((book, i) => {
                const hasCover = book.extension === "pdf" && !brokenCovers[book.id];
                const viewable = VIEWABLE_EXTENSIONS.has(book.extension);
                return (
                  <Reveal key={book.id} delay={Math.min(i, 8) * 40}>
                    <div className="flex h-full flex-col gap-2.5 rounded-2xl border border-border-light bg-white p-2.5 shadow-[0_8px_24px_-16px_rgba(41,19,21,0.28)] transition hover:-translate-y-0.5">
                      <div className="relative aspect-[3/4] w-full overflow-hidden rounded-xl bg-note-bg">
                        <div className="absolute inset-0 grid place-items-center text-note-icon">
                          <FileText className="h-9 w-9" />
                        </div>
                        {hasCover && (
                          <img
                            src={publicBooksApi.coverUrl(book.id)}
                            alt=""
                            loading="lazy"
                            className="absolute inset-0 h-full w-full object-cover"
                            onError={() => setBrokenCovers((prev) => ({ ...prev, [book.id]: true }))}
                          />
                        )}
                        <span className="absolute right-1.5 top-1.5 rounded-full bg-black/55 px-2 py-0.5 text-[10px] font-semibold uppercase text-white">
                          {book.extension}
                        </span>
                      </div>

                      <div className="flex-1 px-0.5">
                        <p className="line-clamp-2 text-sm font-semibold text-text-primary">{book.title}</p>
                        <div className="mt-1.5 flex flex-wrap items-center gap-1.5 text-xs text-text-tertiary">
                          {book.grade_hint && (
                            <span className="rounded-full bg-primary-50 px-2 py-0.5 font-medium text-primary-dark">
                              {t("resources.grade").replace("{n}", book.grade_hint)}
                            </span>
                          )}
                          <span>{formatSize(book.size_bytes)}</span>
                        </div>
                      </div>

                      <div className="flex gap-1.5">
                        {viewable && (
                          <a
                            href={publicBooksApi.viewUrl(book.id)}
                            target="_blank"
                            rel="noopener noreferrer"
                            className="flex flex-1 items-center justify-center gap-1.5 rounded-full border border-border-light px-2 py-2 text-xs font-semibold text-text-secondary transition hover:border-primary/30 hover:text-primary-dark"
                          >
                            <Eye className="h-3.5 w-3.5" />
                            {t("resources.view")}
                          </a>
                        )}
                        <a
                          href={publicBooksApi.downloadUrl(book.id)}
                          download
                          className="flex flex-1 items-center justify-center gap-1.5 rounded-full bg-gradient-to-b from-primary-light to-primary px-2 py-2 text-xs font-semibold text-white shadow-[0_3px_0_0_var(--color-primary-dark)] transition hover:-translate-y-0.5"
                        >
                          <Download className="h-3.5 w-3.5" />
                          {t("resources.download")}
                        </a>
                      </div>
                    </div>
                  </Reveal>
                );
              })}
            </div>
          )}
        </>
      )}
    </section>
  );
}
