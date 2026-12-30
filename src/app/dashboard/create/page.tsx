"use client";

import { useEffect, useRef, useState, type ReactNode } from "react";
import Link from "next/link";
import { useSearchParams } from "next/navigation";
import {
  AlertCircle, ArrowLeft, ArrowRight, Check, ChevronRight, Clock, Download, Loader2, Plus, X,
} from "lucide-react";
import { ApiError, downloadAllZip, materialsApi, type GenerateAllResult, type MaterialType } from "@/lib/api";
import { bookApi } from "@/lib/book-api";
import { useAuth } from "@/lib/auth-context";
import { useLocale } from "@/lib/i18n";
import { consumeWasBackNavigation } from "@/lib/back-navigation";
import { CREATE_TEXT } from "@/lib/create-text";
import {
  DEFAULT_ANSWERS, QUESTIONS, answersForAi, difficultyIndex, type Answers, type Question,
} from "@/lib/create-questions";
import {
  CLASSES, LANGUAGES, LANGUAGE_LABEL_KEYS, LEVELS, MATERIAL_TYPE_LABEL_KEY, SUBJECTS, SUBJECT_LABEL_KEYS,
  TEST_TYPES, TEST_TYPE_LABEL_KEYS,
} from "@/lib/material-types";
import PageHeader from "@/components/dashboard/PageHeader";
import TypeIcon from "@/components/dashboard/TypeIcon";

type CreatableType = Exclude<MaterialType, "igra">;
const TYPES: CreatableType[] = ["konspekt", "lektsiya", "test", "prezentatsiya", "amaliy"];
const MAX_TOPICS = 6;
const PRICE_SOMONI = 1; // per material, see backend/app/limits.py
const RESULT_KEY = "rahnamo:create:runs";
const ORDER_POLL_MS = 10_000;
const PREFS_KEY = "rahnamo:create:prefs";

interface Run {
  topic: string;
  status: "waiting" | "working" | "queued" | "done" | "failed";
  result?: GenerateAllResult;
  error?: string;
}
interface Prefs { grade?: string; subject?: string; answers?: Partial<Answers> }

const FIELD =
  "w-full rounded-lg border border-border bg-white px-3 py-2.5 text-sm text-text-primary outline-none transition placeholder:text-text-tertiary focus:border-primary focus:ring-2 focus:ring-primary/15";

function loadPrefs(): Prefs {
  try {
    return JSON.parse(localStorage.getItem(PREFS_KEY) ?? "{}") ?? {};
  } catch {
    return {};
  }
}

/** Saved answers, limited to options that still exist. */
function restoreAnswers(saved?: Partial<Answers>): Answers {
  const answers = { ...DEFAULT_ANSWERS };
  for (const q of QUESTIONS) {
    const kept = saved?.[q.id]?.filter?.((id) => q.options.some((x) => x.id === id));
    if (kept && (kept.length || q.multi)) answers[q.id] = kept;
  }
  return answers;
}

function loadRuns(): { language: string; types: CreatableType[]; runs: Run[] } | null {
  try {
    if (!consumeWasBackNavigation()) return null;
    const raw = sessionStorage.getItem(RESULT_KEY);
    return raw ? JSON.parse(raw) : null;
  } catch {
    return null;
  }
}

const materialHref = (type: MaterialType, id: string) =>
  type === "prezentatsiya" ? `/dashboard/presentations/${id}/edit` : `/dashboard/materials/${type}/${id}`;

export default function CreatePage() {
  const { t, locale } = useLocale();
  const text = CREATE_TEXT[locale];
  const params = useSearchParams();
  const { user, setUser } = useAuth();

  const [prefs] = useState(loadPrefs);
  const [restored] = useState(loadRuns);
  const [step, setStep] = useState<1 | 2 | 3>(1);
  const [types, setTypes] = useState<CreatableType[]>(() => {
    if (restored) return restored.types;
    const wanted = params.get("type");
    if (wanted === "all") return [...TYPES];
    return TYPES.filter((x) => x === wanted);
  });
  const [grade, setGrade] = useState(prefs.grade && CLASSES.includes(prefs.grade) ? prefs.grade : CLASSES[6]);
  const [subject, setSubject] = useState(prefs.subject && SUBJECTS.includes(prefs.subject) ? prefs.subject : SUBJECTS[0]);
  const [language, setLanguage] = useState(
    () => restored?.language ?? (LANGUAGES.includes(user?.language ?? "") ? user!.language : LANGUAGES[0]),
  );
  const [series, setSeries] = useState(params.get("mode") === "week");
  const [topics, setTopics] = useState<string[]>([""]);
  const [answers, setAnswers] = useState<Answers>(() => restoreAnswers(prefs.answers));
  const [goal, setGoal] = useState("");
  const [wishes, setWishes] = useState("");
  const [slideCount, setSlideCount] = useState(10);
  const [questionCount, setQuestionCount] = useState(10);
  const [testType, setTestType] = useState("mixed");
  const [suggestions, setSuggestions] = useState<string[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [runs, setRuns] = useState<Run[] | null>(restored?.runs ?? null);
  const [zipping, setZipping] = useState<number | null>(null);

  // The textbook is found in the background: the teacher never picks it, and
  // a lesson without one is written from the model's own knowledge.
  const book = useRef<Promise<string | null>>(Promise.resolve(null));
  useEffect(() => {
    const controller = new AbortController();
    book.current = bookApi.autoSelect(subject, grade, controller.signal).then(
      ({ source, topics: found }) => {
        if (!controller.signal.aborted) setSuggestions((found?.topics ?? []).filter((x) => x !== x.toUpperCase()));
        return source.id;
      },
      () => {
        if (!controller.signal.aborted) setSuggestions([]);
        return null;
      },
    );
    return () => controller.abort();
  }, [subject, grade]);

  const shownTopics = series ? topics : topics.slice(0, 1);
  const filled = shownTopics.map((x) => x.trim()).filter(Boolean);
  const price = types.length * Math.max(filled.length, 1) * PRICE_SOMONI;
  const running = runs?.some((r) => r.status === "waiting" || r.status === "working") ?? false;

  // Queued materials are made on the server; the list only follows them.
  const orders = (runs ?? []).filter((r) => r.status === "queued").map((r) => r.result?.order_id).join(",");
  useEffect(() => {
    if (!orders) return;
    const timer = setInterval(() => {
      for (const id of orders.split(",")) {
        materialsApi.generationOrder(id).then(
          (order) => {
            if (order.status !== "done") return;
            setRuns((prev) => prev && prev.map((r) => {
              if (r.result?.order_id !== id || r.status !== "queued") return r;
              const ids = { ...r.result.ids, ...order.ids };
              return {
                ...r,
                status: Object.keys(ids).length ? "done" : "failed",
                result: { ...r.result, ids, content: { ...r.result.content, ...order.content }, queued: null },
              };
            }));
          },
          () => {}, // asked again in a moment
        );
      }
    }, ORDER_POLL_MS);
    return () => clearInterval(timer);
  }, [orders]);

  useEffect(() => {
    if (!runs || running) return;
    try {
      sessionStorage.setItem(RESULT_KEY, JSON.stringify({ language, types, runs }));
    } catch {
      // Too large or blocked: the materials are saved in the account anyway.
    }
  }, [runs, running, language, types]);

  function toggleType(type: CreatableType) {
    setTypes((prev) => TYPES.filter((x) => (x === type ? !prev.includes(x) : prev.includes(x))));
  }

  function answer(q: Question, id: string) {
    setAnswers((prev) => ({
      ...prev,
      [q.id]: !q.multi ? [id] : prev[q.id].includes(id) ? prev[q.id].filter((x) => x !== id) : [...prev[q.id], id],
    }));
  }

  function takeSuggestion(value: string) {
    setTopics((prev) => {
      if (!series) return [value];
      const empty = prev.findIndex((x) => !x.trim());
      if (empty >= 0) return prev.map((x, i) => (i === empty ? value : x));
      return prev.length < MAX_TOPICS ? [...prev, value] : prev;
    });
  }

  function go(next: 1 | 2 | 3) {
    if (next > 1) {
      const problem = types.length === 0 ? text.needType : filled.length === 0 ? text.needTopic : null;
      setError(problem);
      if (problem) return setStep(1);
    }
    setStep(next);
    window.scrollTo({ top: 0 });
  }

  async function generateOne(topic: string, index: number, sourceId: string | null): Promise<GenerateAllResult> {
    const body = {
      topic,
      subject,
      language,
      grade,
      level: LEVELS[difficultyIndex(answers)],
      slide_count: slideCount,
      question_count: questionCount,
      test_type: testType,
      include_examples: true,
      teacher_context: answersForAi(answers, goal, wishes, filled, index),
      types,
    };
    if (sourceId) {
      try {
        return await bookApi.generate({ ...body, source_id: sourceId, scope: "all" });
      } catch (err) {
        // The prepared textbook has expired on the server: go on without it.
        if (!(err instanceof ApiError) || (err.status !== 404 && err.status !== 410)) throw err;
      }
    }
    return materialsApi.generateAll(body);
  }

  async function submit() {
    if (types.length === 0 || filled.length === 0) return go(2);
    setError(null);
    try {
      localStorage.setItem(PREFS_KEY, JSON.stringify({ grade, subject, answers } satisfies Prefs));
    } catch {
      // Remembering the answers is optional.
    }
    const list: Run[] = filled.map((topic) => ({ topic, status: "waiting" }));
    const update = (i: number, patch: Partial<Run>) =>
      setRuns((prev) => prev && prev.map((r, n) => (n === i ? { ...r, ...patch } : r)));
    setRuns(list);
    window.scrollTo({ top: 0 });
    const sourceId = await book.current;
    // One after another: a week of lessons at once would hit the AI limits.
    for (let i = 0; i < list.length; i++) {
      update(i, { status: "working" });
      try {
        const result = await generateOne(list[i].topic, i, sourceId);
        const made = TYPES.some((type) => result.ids?.[type]);
        update(i, { status: result.order_id ? "queued" : made ? "done" : "failed", result });
        const left = (result as { balance_somoni?: number }).balance_somoni;
        if (user && typeof left === "number") setUser({ ...user, balance_somoni: left });
      } catch (err) {
        update(i, { status: "failed", error: err instanceof ApiError ? err.message : text.error });
      }
    }
  }

  async function zip(index: number) {
    const run = runs?.[index];
    if (!run?.result) return;
    setZipping(index);
    setError(null);
    try {
      const { konspekt, test, prezentatsiya, lektsiya, amaliy } = run.result.content;
      await downloadAllZip({ topic: run.topic, language, konspekt, test, prezentatsiya, lektsiya, amaliy });
    } catch (err) {
      setError(err instanceof ApiError ? err.message : text.error);
    } finally {
      setZipping(null);
    }
  }

  function startOver() {
    setRuns(null);
    setTopics([""]);
    setGoal("");
    setWishes("");
    setStep(1);
    try {
      sessionStorage.removeItem(RESULT_KEY);
    } catch {
      // Nothing to clear.
    }
  }

  if (runs) {
    const anyDone = runs.some((r) => r.status === "done");
    const queued = orders !== "";
    return (
      <div className="mx-auto max-w-3xl px-4 pt-6 sm:px-6" aria-live="polite" aria-busy={running}>
        <PageHeader
          title={running ? text.working : queued ? text.queuedTitle : anyDone ? text.doneTitle : text.noneTitle}
          subtitle={running ? text.workingHint : queued ? text.queuedHint : anyDone ? text.doneHint : text.refund}
        />
        {error && <Notice>{error}</Notice>}
        <ul className="space-y-3">
          {runs.map((run, i) => {
            const failed = run.status === "done" ? types.filter((type) => !run.result?.ids?.[type]) : [];
            return (
              <li key={i} className="overflow-hidden rounded-xl border border-border-light bg-white">
                <div className="flex items-center gap-3 px-4 py-3">
                  <RunMark status={run.status} />
                  <p className="min-w-0 flex-1 text-sm font-semibold text-text-primary">{run.topic}</p>
                  <span className="shrink-0 text-xs text-text-tertiary">
                    {{ waiting: text.waiting, working: text.now, queued: text.queued, done: text.ready, failed: text.failed }[run.status]}
                  </span>
                  {run.status === "done" && types.length - failed.length > 1 && (
                    <button type="button" onClick={() => zip(i)} disabled={zipping !== null}
                      className="flex shrink-0 items-center gap-1.5 rounded-lg border border-border px-2.5 py-1.5 text-xs font-medium text-text-primary transition hover:bg-surface-muted disabled:opacity-50">
                      {zipping === i ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <Download className="h-3.5 w-3.5" />}
                      <span className="max-sm:sr-only">{text.zip}</span>
                    </button>
                  )}
                </div>
                {run.status === "failed" && (
                  <p className="border-t border-border-light px-4 py-2.5 text-xs text-text-secondary">
                    {run.error ?? text.error} {text.refund}
                  </p>
                )}
                {(run.status === "working" || run.status === "queued" || run.status === "done") && (
                  <ul className="divide-y divide-border-light border-t border-border-light">
                    {types.map((type) => {
                      const id = run.result?.ids?.[type];
                      const row = (
                        <>
                          <TypeIcon type={type} small />
                          <span className="flex-1 text-sm text-text-primary">{t(MATERIAL_TYPE_LABEL_KEY[type])}</span>
                        </>
                      );
                      if (id) {
                        return (
                          <li key={type}>
                            <Link href={materialHref(type, id)} className="flex items-center gap-3 px-4 py-2.5 transition hover:bg-surface-muted">
                              {row}
                              <span className="text-xs font-medium text-primary">{text.open}</span>
                              <ChevronRight className="h-4 w-4 text-text-tertiary" />
                            </Link>
                          </li>
                        );
                      }
                      return (
                        <li key={type} className="flex items-center gap-3 px-4 py-2.5">
                          {row}
                          {run.status === "working"
                            ? <Loader2 className="h-4 w-4 animate-spin text-text-tertiary" />
                            : <span className="text-xs text-text-tertiary">{run.status === "queued" ? text.queued : text.failed}</span>}
                        </li>
                      );
                    })}
                  </ul>
                )}
                {failed.length > 0 && (
                  <p className="border-t border-border-light px-4 py-2.5 text-xs text-text-secondary">{text.refund}</p>
                )}
              </li>
            );
          })}
        </ul>
        {!running && (
          <button type="button" onClick={startOver}
            className="mt-4 inline-flex items-center gap-2 rounded-lg px-4 py-2.5 text-sm font-semibold btn-3d">
            <Plus className="h-4 w-4" />
            {text.again}
          </button>
        )}
      </div>
    );
  }

  const label = (q: Question) => q.options.filter((x) => answers[q.id].includes(x.id)).map((x) => x.label[locale]).join(", ");

  return (
    <div className="mx-auto max-w-5xl px-4 pt-6 sm:px-6 lg:px-8">
      <PageHeader title={text.title} subtitle={text.subtitle} />

      <ol className="mb-4 flex gap-2">
        {text.steps.map((name, i) => {
          const n = (i + 1) as 1 | 2 | 3;
          return (
            <li key={name} className="flex-1">
              <button type="button" onClick={() => go(n)} aria-current={step === n ? "step" : undefined}
                className={`w-full border-t-2 pt-2 text-left text-sm transition ${
                  step === n ? "border-primary font-semibold text-text-primary"
                    : step > n ? "border-primary/40 text-text-secondary" : "border-border text-text-tertiary"}`}>
                <span className="mr-1.5 tabular-nums">{n}.</span>{name}
              </button>
            </li>
          );
        })}
      </ol>

      {error && <Notice>{error}</Notice>}

      <div className="grid items-start gap-4 lg:grid-cols-[minmax(0,1fr)_17rem]">
        <div className="space-y-6 rounded-xl border border-border-light bg-white p-4 sm:p-6">
          {step === 1 && (
            <>
              <section>
                <div className="mb-2 flex items-baseline justify-between gap-3">
                  <Title hint={text.whatHint}>{text.what}</Title>
                  <button type="button" onClick={() => setTypes(types.length === TYPES.length ? [] : [...TYPES])}
                    className="shrink-0 text-sm font-medium text-primary hover:underline">{text.all}</button>
                </div>
                <div className="grid gap-2 sm:grid-cols-2 xl:grid-cols-3">
                  {TYPES.map((type) => {
                    const on = types.includes(type);
                    return (
                      <button key={type} type="button" role="checkbox" aria-checked={on} onClick={() => toggleType(type)}
                        className={`flex items-center gap-2.5 rounded-lg border px-3 py-2 text-left text-sm font-medium transition ${
                          on ? "border-primary bg-primary-50 text-text-primary" : "border-border bg-white text-text-secondary hover:border-text-tertiary"}`}>
                        <TypeIcon type={type} small />
                        <span className="min-w-0 flex-1 leading-tight">{t(MATERIAL_TYPE_LABEL_KEY[type])}</span>
                        <span className={`grid h-4.5 w-4.5 shrink-0 place-items-center rounded border ${on ? "border-primary bg-primary text-white" : "border-border"}`}>
                          {on && <Check className="h-3 w-3" strokeWidth={3} />}
                        </span>
                      </button>
                    );
                  })}
                </div>
              </section>

              <section className="grid gap-3 sm:grid-cols-3">
                <Labelled label={text.grade}>
                  <select value={grade} onChange={(e) => setGrade(e.target.value)} className={FIELD}>
                    {CLASSES.map((c) => <option key={c} value={c}>{parseInt(c, 10)}</option>)}
                  </select>
                </Labelled>
                <Labelled label={text.subject}>
                  <select value={subject} onChange={(e) => setSubject(e.target.value)} className={FIELD}>
                    {SUBJECTS.map((s) => <option key={s} value={s}>{SUBJECT_LABEL_KEYS[s] ? t(SUBJECT_LABEL_KEYS[s]) : s}</option>)}
                  </select>
                </Labelled>
                <Labelled label={text.language}>
                  <select value={language} onChange={(e) => setLanguage(e.target.value)} className={FIELD}>
                    {LANGUAGES.map((l) => <option key={l} value={l}>{t(LANGUAGE_LABEL_KEYS[l])}</option>)}
                  </select>
                </Labelled>
              </section>

              <section>
                <div className="mb-2 flex flex-wrap items-center justify-between gap-2">
                  <Title hint={series ? text.manyHint : text.topicHint}>{text.topic}</Title>
                  <div className="flex rounded-lg border border-border p-0.5 text-sm" role="radiogroup" aria-label={text.topic}>
                    {[false, true].map((many) => (
                      <button key={String(many)} type="button" role="radio" aria-checked={series === many} onClick={() => setSeries(many)}
                        className={`rounded-md px-3 py-1 font-medium transition ${series === many ? "bg-text-primary text-white" : "text-text-secondary hover:text-text-primary"}`}>
                        {many ? text.many : text.one}
                      </button>
                    ))}
                  </div>
                </div>
                <div className="space-y-2">
                  {shownTopics.map((value, i) => (
                    <div key={i} className="flex items-center gap-2">
                      {series && <span className="w-5 shrink-0 text-sm tabular-nums text-text-tertiary">{i + 1}.</span>}
                      <input value={value} maxLength={200} aria-label={text.topic} placeholder={text.topicPh} className={FIELD}
                        list="create-topics"
                        onChange={(e) => setTopics((prev) => prev.map((x, n) => (n === i ? e.target.value : x)))} />
                      {series && topics.length > 1 && (
                        <button type="button" aria-label={text.remove} onClick={() => setTopics((prev) => prev.filter((_, n) => n !== i))}
                          className="shrink-0 rounded-lg p-2 text-text-tertiary transition hover:bg-surface-muted hover:text-text-primary">
                          <X className="h-4 w-4" />
                        </button>
                      )}
                    </div>
                  ))}
                  <datalist id="create-topics">
                    {suggestions.map((s) => <option key={s} value={s} />)}
                  </datalist>
                </div>
                {series && topics.length < MAX_TOPICS && (
                  <button type="button" onClick={() => setTopics((prev) => [...prev, ""])}
                    className="mt-2 inline-flex items-center gap-1.5 text-sm font-medium text-primary hover:underline">
                    <Plus className="h-4 w-4" />{text.addTopic}
                  </button>
                )}
                {suggestions.length > 0 && (
                  <details className="mt-3 rounded-lg border border-border-light">
                    <summary className="cursor-pointer px-3 py-2 text-sm font-medium text-text-secondary">{text.suggestions}</summary>
                    <ul className="max-h-52 divide-y divide-border-light overflow-y-auto border-t border-border-light">
                      {suggestions.map((s) => (
                        <li key={s}>
                          <button type="button" onClick={() => takeSuggestion(s)}
                            className="w-full px-3 py-2 text-left text-sm text-text-primary transition hover:bg-surface-muted">{s}</button>
                        </li>
                      ))}
                    </ul>
                  </details>
                )}
              </section>
            </>
          )}

          {step === 2 && QUESTIONS.filter((q) => q.step === 2).map((q) => (
            <Choice key={q.id} question={q} chosen={answers[q.id]} onPick={(id) => answer(q, id)} />
          ))}

          {step === 3 && (
            <>
              {QUESTIONS.filter((q) => q.step === 3).map((q) => (
                <Choice key={q.id} question={q} chosen={answers[q.id]} onPick={(id) => answer(q, id)} />
              ))}
              {(types.includes("prezentatsiya") || types.includes("test")) && (
                <div className="grid gap-3 sm:grid-cols-3">
                  {types.includes("prezentatsiya") && (
                    <Labelled label={text.slides}>
                      <select value={slideCount} onChange={(e) => setSlideCount(Number(e.target.value))} className={FIELD}>
                        {[6, 8, 10, 12, 15, 20].map((n) => <option key={n}>{n}</option>)}
                      </select>
                    </Labelled>
                  )}
                  {types.includes("test") && (
                    <>
                      <Labelled label={text.questions}>
                        <select value={questionCount} onChange={(e) => setQuestionCount(Number(e.target.value))} className={FIELD}>
                          {[5, 10, 15, 20, 25, 30].map((n) => <option key={n}>{n}</option>)}
                        </select>
                      </Labelled>
                      <Labelled label={text.testType}>
                        <select value={testType} onChange={(e) => setTestType(e.target.value)} className={FIELD}>
                          {TEST_TYPES.map((x) => <option key={x.value} value={x.value}>{t(TEST_TYPE_LABEL_KEYS[x.value])}</option>)}
                        </select>
                      </Labelled>
                    </>
                  )}
                </div>
              )}
              <Labelled label={text.goal} note={text.optional}>
                <input value={goal} maxLength={400} onChange={(e) => setGoal(e.target.value)} placeholder={text.goalPh} className={FIELD} />
              </Labelled>
              <Labelled label={text.wishes} note={text.optional}>
                <textarea value={wishes} maxLength={600} rows={3} onChange={(e) => setWishes(e.target.value)} placeholder={text.wishesPh} className={`${FIELD} resize-y`} />
              </Labelled>
            </>
          )}
        </div>

        <aside className="rounded-xl border border-border-light bg-white p-4 lg:sticky lg:top-4">
          <h2 className="mb-3 text-sm font-semibold text-text-primary">{text.summary}</h2>
          <dl className="space-y-2 text-sm">
            <Row name={text.materials}>{types.map((x) => t(MATERIAL_TYPE_LABEL_KEY[x])).join(", ") || "–"}</Row>
            <Row name={text.lessons}>{filled.length > 1 ? filled.length : filled[0] || "–"}</Row>
            <Row name={`${text.grade}, ${text.subject.toLowerCase()}`}>
              {parseInt(grade, 10)}, {SUBJECT_LABEL_KEYS[subject] ? t(SUBJECT_LABEL_KEYS[subject]) : subject}
            </Row>
            {step > 1 && <Row name={text.steps[1]}>{label(QUESTIONS[0])}, {label(QUESTIONS[3])}</Row>}
          </dl>
          <dl className="mt-3 space-y-1 border-t border-border-light pt-3 text-sm">
            <div className="flex justify-between font-semibold text-text-primary">
              <dt>{text.price}</dt><dd>{types.length ? price : 0} {text.somoni}</dd>
            </div>
            {user && (
              <div className="flex justify-between text-text-secondary">
                <dt>{text.balance}</dt><dd>{user.balance_somoni.toFixed(2)} {text.somoni}</dd>
              </div>
            )}
          </dl>
          {user && types.length > 0 && user.balance_somoni < price && (
            <Link href="/dashboard/billing" className="mt-2 inline-block text-sm font-medium text-primary hover:underline">{text.topUp}</Link>
          )}
          <div className="mt-4 flex gap-2">
            {step > 1 && (
              <button type="button" onClick={() => go((step - 1) as 1 | 2)} aria-label={text.back} title={text.back}
                className="grid w-11 shrink-0 place-items-center rounded-lg border border-border text-text-secondary transition hover:bg-surface-muted">
                <ArrowLeft className="h-4 w-4" />
              </button>
            )}
            <button type="button" onClick={() => (step < 3 ? go((step + 1) as 2 | 3) : submit())}
              className="flex flex-1 items-center justify-center gap-2 rounded-lg px-4 py-2.5 text-sm font-semibold btn-3d">
              {step < 3 ? text.next : text.create}
              {step < 3 && <ArrowRight className="h-4 w-4" />}
            </button>
          </div>
        </aside>
      </div>
    </div>
  );
}

function Notice({ children }: { children: ReactNode }) {
  return (
    <p role="alert" className="mb-4 flex items-start gap-2 rounded-lg border border-primary/25 bg-primary-50 px-3 py-2.5 text-sm text-primary-dark">
      <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" />{children}
    </p>
  );
}

function Title({ children, hint }: { children: ReactNode; hint?: string }) {
  return (
    <div>
      <h2 className="text-sm font-semibold text-text-primary">{children}</h2>
      {hint && <p className="mt-0.5 text-xs text-text-tertiary">{hint}</p>}
    </div>
  );
}

function Labelled({ label, note, children }: { label: string; note?: string; children: ReactNode }) {
  return (
    <label className="block">
      <span className="mb-1.5 block text-sm font-semibold text-text-primary">
        {label}{note && <span className="ml-1.5 font-normal text-text-tertiary">({note})</span>}
      </span>
      {children}
    </label>
  );
}

function Row({ name, children }: { name: string; children: ReactNode }) {
  return (
    <div>
      <dt className="text-xs text-text-tertiary">{name}</dt>
      <dd className="break-words text-text-primary">{children}</dd>
    </div>
  );
}

function RunMark({ status }: { status: Run["status"] }) {
  if (status === "working") return <Loader2 className="h-5 w-5 shrink-0 animate-spin text-primary" />;
  if (status === "done") return <Check className="h-5 w-5 shrink-0 text-success" strokeWidth={2.5} />;
  if (status === "failed") return <X className="h-5 w-5 shrink-0 text-primary" strokeWidth={2.5} />;
  return <Clock className="h-5 w-5 shrink-0 text-text-tertiary" />;
}

function Choice({ question, chosen, onPick }: { question: Question; chosen: string[]; onPick: (id: string) => void }) {
  const { locale } = useLocale();
  return (
    <fieldset>
      <legend className="mb-2 text-sm font-semibold text-text-primary">{question.title[locale]}</legend>
      <div className="flex flex-wrap gap-2">
        {question.options.map((option) => {
          const on = chosen.includes(option.id);
          return (
            <button key={option.id} type="button" role={question.multi ? "checkbox" : "radio"} aria-checked={on} onClick={() => onPick(option.id)}
              className={`inline-flex items-center gap-1.5 rounded-lg border px-3 py-2 text-sm font-medium transition ${
                on ? "border-primary bg-primary-50 text-primary-dark" : "border-border bg-white text-text-secondary hover:border-text-tertiary hover:text-text-primary"}`}>
              {question.multi && on && <Check className="h-3.5 w-3.5" strokeWidth={3} />}
              {option.label[locale]}
            </button>
          );
        })}
      </div>
    </fieldset>
  );
}
