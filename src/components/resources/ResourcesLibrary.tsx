"use client";

import { useEffect, useMemo, useState, type ReactNode } from "react";
import Link from "next/link";
import { FileText, Search, Download, Loader2, BookOpen, ArrowLeft, Eye, ChevronRight, X } from "lucide-react";
import { publicBooksApi, type BookLibraryItem } from "@/lib/book-api";
import { useT } from "@/lib/i18n";
import type { MessageKey } from "@/lib/messages";
import { CLASSES, SUBJECTS, SUBJECT_LABEL_KEYS, getSubjectAccent } from "@/lib/material-types";
import Reveal from "@/components/Reveal";

const FIELD =
  "w-full rounded-xl border border-border bg-white px-4 py-3 text-sm text-text-primary shadow-[inset_0_2px_3px_rgba(0,0,0,0.04)] outline-none transition focus:border-primary focus:ring-4 focus:ring-primary/10";
const SELECT = `${FIELD} appearance-none`;

const ALL = "__all__";
// Cards rendered per "page" of a flat list, and per grade shelf.
const PAGE = 30;
const SHELF = 12;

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

// getSubjectAccent only knows the core subjects (it also colours
// presentations, so it is not extended here); the catalog needs a colour
// for every subject so a shelf of near-identical white covers can still be
// told apart at a glance.
const EXTRA_ACCENTS: Record<string, string> = {
  "Забони арабӣ": "#0d7a5f",
  "Забони фаронсавӣ": "#2b4fa8",
  "Забони немисӣ": "#4b5563",
  "Санъат": "#d9468f",
  "Суруд ва мусиқӣ": "#c2410c",
  "Технология": "#57534e",
  "Интихоби касб": "#0f766e",
  "Маърифати оиладорӣ": "#be185d",
  "Омодагии ибтидоии ҳарбӣ": "#4d7c0f",
  "Ҳуқуқ": "#1e3a8a",
  "Табиатшиносӣ": "#15803d",
  "Тарбияи ҷисмонӣ": "#ea580c",
  "Ҷомеашиносӣ": "#7c2d12",
  "Соати тарбиявӣ": "#9333ea",
  "Синфҳои ибтидоӣ": "#db2777",
};
const NEUTRAL_ACCENT = "#9ca3af";

function accentFor(label: string | null | undefined): string {
  if (!label) return NEUTRAL_ACCENT;
  return EXTRA_ACCENTS[label] ?? getSubjectAccent(label);
}

const SUBJECT_ORDER = new Map(SUBJECTS.map((s, i) => [s, i]));
const KIND_RANK: Record<string, number> = { textbook: 0, guide: 1, konspekt: 2, test: 3, plan: 4 };
const KIND_LABEL: Partial<Record<string, MessageKey>> = {
  guide: "resources.kind.guide",
  konspekt: "resources.kind.konspekt",
  test: "resources.kind.test",
  plan: "resources.kind.plan",
};

function bySubjectThenTitle(a: BookLibraryItem, b: BookLibraryItem): number {
  const sa = a.subject_label ? SUBJECT_ORDER.get(a.subject_label) ?? 900 : 999;
  const sb = b.subject_label ? SUBJECT_ORDER.get(b.subject_label) ?? 900 : 999;
  if (sa !== sb) return sa - sb;
  // The textbook itself first, then its guides, notes, tests and plans.
  const ka = KIND_RANK[a.kind ?? "textbook"] ?? 0;
  const kb = KIND_RANK[b.kind ?? "textbook"] ?? 0;
  if (ka !== kb) return ka - kb;
  // Uzbekistan's Tajik-language editions ("Tojikcha ...") after the
  // Tajikistan curriculum's own textbook.
  const ua = a.title.startsWith("Tojikcha") ? 1 : 0;
  const ub = b.title.startsWith("Tojikcha") ? 1 : 0;
  if (ua !== ub) return ua - ub;
  // Larger first: a full textbook is megabytes, while a plan or a test
  // paper whose title doesn't say so is usually well under one.
  if (a.size_bytes !== b.size_bytes) return b.size_bytes - a.size_bytes;
  return a.title.localeCompare(b.title);
}

function formatSize(bytes: number): string {
  const mb = bytes / (1024 * 1024);
  if (mb >= 1) return `${mb.toFixed(1)} MB`;
  return `${Math.max(1, Math.round(bytes / 1024))} KB`;
}

function gradeNumber(value: string): string {
  return value.split(" ")[0];
}

function GradeTile({ label, active, onClick }: { label: string; active: boolean; onClick: () => void }) {
  return (
    <button
      onClick={onClick}
      aria-pressed={active}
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

function BookCard({ book, compact = false }: { book: BookLibraryItem; compact?: boolean }) {
  const t = useT();
  const [coverBroken, setCoverBroken] = useState(false);
  const hasCover = book.extension === "pdf" && !coverBroken;
  const viewable = VIEWABLE_EXTENSIONS.has(book.extension);
  const subjectName = book.subject_label
    ? (SUBJECT_LABEL_KEYS[book.subject_label] ? t(SUBJECT_LABEL_KEYS[book.subject_label]) : book.subject_label)
    : null;
  const accent = accentFor(book.subject_label);
  // A textbook with a known subject reads best as "Algebra · Grade 10";
  // the raw (cleaned) file title stays underneath for the edition/author.
  const headline = book.category !== "other" && subjectName ? subjectName : book.title;
  const showSubtitle = headline !== book.title;
  const kindKey = book.kind ? KIND_LABEL[book.kind] ?? null : null;

  return (
    <div
      className={`group flex flex-col overflow-hidden rounded-2xl border border-border-light bg-white shadow-[0_8px_24px_-16px_rgba(41,19,21,0.28)] transition hover:-translate-y-0.5 hover:shadow-[0_14px_30px_-18px_rgba(41,19,21,0.4)] ${
        compact ? "w-40 shrink-0 snap-start sm:w-44" : "h-full"
      }`}
    >
      <div className="relative aspect-[3/4] w-full overflow-hidden bg-note-bg">
        <div className="absolute inset-0 grid place-items-center text-note-icon">
          <FileText className="h-9 w-9" />
        </div>
        {hasCover && (
          <img
            src={publicBooksApi.coverUrl(book.id)}
            alt=""
            loading="lazy"
            decoding="async"
            className="absolute inset-0 h-full w-full object-cover"
            onError={() => setCoverBroken(true)}
          />
        )}
        <span className="absolute right-1.5 top-1.5 rounded-full bg-black/55 px-2 py-0.5 text-[10px] font-semibold uppercase text-white">
          {book.extension}
        </span>
        {kindKey && (
          <span className="absolute left-1.5 top-1.5 rounded-full bg-white/90 px-2 py-0.5 text-[10px] font-semibold text-text-primary shadow-sm">
            {t(kindKey)}
          </span>
        )}
        {/* subject colour strip: tells near-identical white covers apart */}
        <span className="absolute inset-x-0 bottom-0 h-1.5" style={{ backgroundColor: accent }} />
      </div>

      <div className="flex flex-1 flex-col gap-1 px-3 pb-3 pt-2.5">
        <p className="line-clamp-2 text-sm font-semibold leading-snug text-text-primary">{headline}</p>
        {showSubtitle && <p className="line-clamp-2 text-xs leading-snug text-text-tertiary">{book.title}</p>}
        <div className="mt-auto flex flex-wrap items-center gap-1.5 pt-1.5 text-xs text-text-tertiary">
          {book.grade_hint && (
            <span className="rounded-full bg-primary-50 px-2 py-0.5 font-medium text-primary-dark">
              {t("resources.grade").replace("{n}", book.grade_hint)}
            </span>
          )}
          <span>{formatSize(book.size_bytes)}</span>
        </div>
        <div className="mt-2 flex gap-1.5">
          {viewable && (
            <a
              href={publicBooksApi.viewUrl(book.id)}
              target="_blank"
              rel="noopener noreferrer"
              aria-label={t("resources.view")}
              title={t("resources.view")}
              className="grid h-9 w-9 shrink-0 place-items-center rounded-full border border-border-light text-text-secondary transition hover:border-primary/30 hover:text-primary-dark"
            >
              <Eye className="h-4 w-4" />
            </a>
          )}
          <a
            href={publicBooksApi.downloadUrl(book.id)}
            download
            className="flex h-9 flex-1 items-center justify-center gap-1.5 rounded-full bg-gradient-to-b from-primary-light to-primary px-2 text-xs font-semibold text-white shadow-[0_3px_0_0_var(--color-primary-dark)] transition hover:-translate-y-0.5"
          >
            <Download className="h-3.5 w-3.5" />
            {t("resources.download")}
          </a>
        </div>
      </div>
    </div>
  );
}

function Grid({ books }: { books: BookLibraryItem[] }) {
  return (
    <div className="grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-4 xl:grid-cols-5">
      {books.map((book) => (
        <BookCard key={book.id} book={book} />
      ))}
    </div>
  );
}

/** A flat list rendered a page at a time, so hundreds of covers are never
 *  requested at once. */
function PagedGrid({ books }: { books: BookLibraryItem[] }) {
  const t = useT();
  const [shown, setShown] = useState(PAGE);
  return (
    <>
      <Grid books={books.slice(0, shown)} />
      {shown < books.length && (
        <div className="mt-6 flex justify-center">
          <button
            onClick={() => setShown((n) => n + PAGE)}
            className="rounded-full border border-border-light bg-white px-5 py-2.5 text-sm font-semibold text-text-secondary transition hover:border-primary/30 hover:text-primary-dark"
          >
            {t("resources.showMore")} ({books.length - shown})
          </button>
        </div>
      )}
    </>
  );
}

function SectionHeading({ title, count, accent, action }: { title: string; count: number; accent?: string; action?: ReactNode }) {
  const t = useT();
  return (
    <div className="mb-3 flex items-center gap-3">
      {accent && <span className="h-3 w-3 shrink-0 rounded-full" style={{ backgroundColor: accent }} />}
      <h2 className="text-lg font-bold text-text-primary">{title}</h2>
      <span className="text-sm text-text-tertiary">{t("resources.books").replace("{n}", String(count))}</span>
      {action && <div className="ml-auto">{action}</div>}
    </div>
  );
}

export default function ResourcesLibrary() {
  const t = useT();
  const [tab, setTab] = useState<"book" | "other">("book");
  const [subject, setSubject] = useState(ALL);
  const [grade, setGrade] = useState(ALL);
  const [docType, setDocType] = useState(ALL);
  const [search, setSearch] = useState("");
  const [reloadToken, setReloadToken] = useState(0);
  // Each response is stored with the request it answers, so a stale or
  // in-flight request reads as "loading" without resetting state in the
  // effect itself.
  const [result, setResult] = useState<{ key: string; books: BookLibraryItem[] | null; error: boolean } | null>(null);

  // Grade goes to the server: unfiltered, it collapses the per-grade
  // copies of a multi-grade book ("5-6") into one; filtered, it must keep
  // the copy filed under that grade. Subject is filtered here.
  const activeGrade = tab === "book" && grade !== ALL ? grade : undefined;
  const requestKey = `${activeGrade ?? ""}|${reloadToken}`;

  useEffect(() => {
    const controller = new AbortController();
    publicBooksApi
      .list(undefined, activeGrade, controller.signal)
      .then((list) => setResult({ key: requestKey, books: list, error: false }))
      .catch(() => {
        if (!controller.signal.aborted) setResult({ key: requestKey, books: null, error: true });
      });
    return () => controller.abort();
  }, [activeGrade, requestKey]);

  const current = result?.key === requestKey ? result : null;
  const books = current?.books ?? null;
  const error = current?.error ?? false;

  const query = search.trim().toLowerCase();

  const visible = useMemo(() => {
    if (!books) return [];
    return books
      .filter((book) => {
        if ((book.category ?? "book") !== tab) return false;
        if (tab === "book" && subject !== ALL && book.subject_label !== subject) return false;
        if (tab === "other" && docType !== ALL && book.doc_type !== docType) return false;
        if (query) {
          const subjectName = book.subject_label && SUBJECT_LABEL_KEYS[book.subject_label]
            ? t(SUBJECT_LABEL_KEYS[book.subject_label]).toLowerCase()
            : "";
          if (!book.title.toLowerCase().includes(query) && !subjectName.includes(query)) return false;
        }
        return true;
      })
      .sort(bySubjectThenTitle);
  }, [books, tab, subject, docType, query, t]);

  // Subjects that actually have books, for the dropdown (no dead options).
  const availableSubjects = useMemo(() => {
    const present = new Set((books ?? []).filter((b) => b.category !== "other").map((b) => b.subject_label));
    return SUBJECTS.filter((s) => present.has(s));
  }, [books]);

  const shelves = useMemo(() => {
    const map = new Map<string, BookLibraryItem[]>();
    for (const book of visible) {
      const key = book.grade_hint ?? "";
      if (!key) continue;
      if (!map.has(key)) map.set(key, []);
      map.get(key)!.push(book);
    }
    return CLASSES.map((c) => gradeNumber(c)).filter((n) => map.has(n)).map((n) => ({ grade: n, books: map.get(n)! }));
  }, [visible]);

  const subjectSections = useMemo(() => {
    const map = new Map<string, BookLibraryItem[]>();
    for (const book of visible) {
      const key = book.subject_label ?? "";
      if (!map.has(key)) map.set(key, []);
      map.get(key)!.push(book);
    }
    return [...map.entries()].map(([label, items]) => ({ label, items }));
  }, [visible]);

  const subjectName = (label: string) =>
    label ? (SUBJECT_LABEL_KEYS[label] ? t(SUBJECT_LABEL_KEYS[label]) : label) : t("resources.subject.other");

  const view: "search" | "shelves" | "subjects" | "flat" =
    tab === "other" ? "flat" : query ? "search" : grade === ALL ? "shelves" : "subjects";

  return (
    <section className="mx-auto w-full max-w-6xl flex-1 px-4 py-10 sm:px-6 sm:py-14">
      <Link href="/" className="mb-6 inline-flex items-center gap-2 text-sm text-text-secondary hover:text-primary">
        <ArrowLeft className="h-4 w-4" />
        {t("common.back")}
      </Link>

      <Reveal className="mx-auto mb-8 max-w-xl text-center">
        <h1 className="text-2xl font-bold text-text-primary sm:text-3xl">{t("resources.title")}</h1>
        <p className="mt-3 text-text-secondary">{t("resources.subtitle")}</p>
      </Reveal>

      <div className="mb-6 flex justify-center">
        <div className="inline-flex rounded-full border border-border-light bg-white p-1 shadow-[inset_0_1px_0_rgba(255,255,255,0.9)]">
          {(["book", "other"] as const).map((value) => (
            <button
              key={value}
              onClick={() => setTab(value)}
              aria-pressed={tab === value}
              className={`rounded-full px-4 py-2 text-sm font-semibold transition ${
                tab === value ? "bg-primary text-white shadow-[0_3px_0_0_var(--color-primary-dark)]" : "text-text-secondary hover:text-primary-dark"
              }`}
            >
              {t(value === "book" ? "resources.tab.books" : "resources.tab.other")}
            </button>
          ))}
        </div>
      </div>

      {tab === "book" && (
        <div className="mb-5 -mx-4 flex gap-2 overflow-x-auto px-4 pb-1 sm:mx-0 sm:flex-wrap sm:justify-center sm:px-0">
          <GradeTile label={t("resources.filter.grade.all")} active={grade === ALL} onClick={() => setGrade(ALL)} />
          {CLASSES.map((c) => (
            <GradeTile key={c} label={gradeNumber(c)} active={grade === c} onClick={() => setGrade(c)} />
          ))}
        </div>
      )}

      <div className="mb-8 grid grid-cols-1 gap-3 sm:grid-cols-[1fr_auto]">
        <div className="relative">
          <Search className="pointer-events-none absolute left-3.5 top-1/2 h-4 w-4 -translate-y-1/2 text-text-tertiary" />
          <input
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder={t("resources.search.placeholder")}
            className={`${FIELD} pl-10 pr-10`}
          />
          {search && (
            <button
              onClick={() => setSearch("")}
              aria-label={t("common.close")}
              className="absolute right-3 top-1/2 grid h-6 w-6 -translate-y-1/2 place-items-center rounded-full text-text-tertiary hover:bg-primary-50 hover:text-primary-dark"
            >
              <X className="h-4 w-4" />
            </button>
          )}
        </div>
        {tab === "book" ? (
          <select value={subject} onChange={(e) => setSubject(e.target.value)} className={SELECT}>
            <option value={ALL}>{t("resources.filter.subject.all")}</option>
            {availableSubjects.map((s) => (
              <option key={s} value={s}>{subjectName(s)}</option>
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
      </div>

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
          <p className="mb-5 text-sm text-text-tertiary">{t("resources.count").replace("{n}", String(visible.length))}</p>

          {visible.length === 0 ? (
            <div className="flex flex-col items-center gap-3 py-16 text-text-secondary">
              <BookOpen className="h-8 w-8 text-text-tertiary" />
              <p>{t("resources.empty")}</p>
            </div>
          ) : view === "shelves" ? (
            <div className="space-y-10">
              {shelves.map((shelf) => (
                <div key={shelf.grade}>
                  <SectionHeading
                    title={t("resources.grade").replace("{n}", shelf.grade)}
                    count={shelf.books.length}
                    action={
                      <button
                        onClick={() => setGrade(CLASSES[Number(shelf.grade) - 1])}
                        className="inline-flex items-center gap-1 rounded-full px-3 py-1.5 text-sm font-semibold text-primary transition hover:bg-primary-50"
                      >
                        {t("resources.seeAll").replace("{n}", String(shelf.books.length))}
                        <ChevronRight className="h-4 w-4" />
                      </button>
                    }
                  />
                  <div className="-mx-4 flex snap-x gap-3 overflow-x-auto px-4 pb-3 sm:mx-0 sm:px-0">
                    {shelf.books.slice(0, SHELF).map((book) => (
                      <BookCard key={book.id} book={book} compact />
                    ))}
                  </div>
                </div>
              ))}
            </div>
          ) : view === "subjects" ? (
            <div className="space-y-10">
              {subjectSections.map((section) => (
                <div key={section.label || "other"}>
                  <SectionHeading
                    title={subjectName(section.label)}
                    count={section.items.length}
                    accent={accentFor(section.label || null)}
                  />
                  <Grid books={section.items} />
                </div>
              ))}
            </div>
          ) : (
            // Remount on every filter change so paging restarts at page one.
            <PagedGrid key={`${tab}|${docType}|${subject}|${query}`} books={visible} />
          )}
        </>
      )}
    </section>
  );
}
