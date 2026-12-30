"use client";

import type { ReactNode } from "react";
import MathText from "./MathText";
import VisualBlockRenderer, { type VisualBlock } from "./VisualBlockRenderer";

/* The parts of a lesson that are data rather than free text: the stage plan,
 * worked examples, tables. (Drawings in content.figures stay in the
 * Word/PDF files only.) They are read-only here and each group
 * goes to its own place in the lesson (see SLOTS in DocumentEditor). */

export type Lang = "ru" | "tg" | "en";
export type SlotName = "stages" | "concepts" | "main" | "check";

const LABELS = {
  objective: { ru: "Цель лекции", tg: "Мақсади лексия", en: "Objective" },
  lecture_plan: { ru: "План лекции", tg: "Нақшаи лексия", en: "Lecture plan" },
  lesson_stages: { ru: "Ход урока", tg: "Рафти дарс", en: "Lesson flow" },
  key_terms: { ru: "Словарь урока", tg: "Луғати дарс", en: "Lesson glossary" },
  key_ideas: { ru: "Главные мысли", tg: "Фикрҳои асосӣ", en: "Key ideas" },
  formulas: { ru: "Формулы", tg: "Формулаҳо", en: "Formulas" },
  concept_cards: { ru: "Понятия подробно", tg: "Шарҳи мафҳумҳо", en: "Concepts in detail" },
  code_blocks: { ru: "Код", tg: "Код", en: "Code" },
  worked_examples: { ru: "Решённые примеры", tg: "Мисолҳои ҳалшуда", en: "Worked examples" },
  real_life_examples: { ru: "Примеры из жизни", tg: "Дар ҳаёти воқеӣ", en: "Real-life examples" },
  practice_problems: { ru: "Практические задачи", tg: "Машқҳои мустақил", en: "Practice problems" },
  quick_check: { ru: "Быстрая проверка", tg: "Санҷиши тез", en: "Quick check" },
  assessment: { ru: "Оценивание", tg: "Арзёбӣ", en: "Assessment" },
  teacher_tips: { ru: "Советы учителю", tg: "Маслиҳат ба омӯзгор", en: "Teacher tips" },
  references: { ru: "Литература", tg: "Адабиёт", en: "References" },
} satisfies Record<string, Record<Lang, string>>;

const ANSWER: Record<Lang, string> = { ru: "Ответ", tg: "Ҷавоб", en: "Answer" };
const MINUTES: Record<Lang, string> = { ru: "мин", tg: "дақ", en: "min" };

type Content = Record<string, unknown>;
type Dict = Record<string, unknown>;

const text = (value: unknown) => (typeof value === "string" ? value.trim() : typeof value === "number" ? String(value) : "");
const strings = (value: unknown) => (Array.isArray(value) ? value.map(text).filter(Boolean) : []);
const dicts = (value: unknown) =>
  Array.isArray(value) ? value.filter((v): v is Dict => typeof v === "object" && v !== null && !Array.isArray(v)) : [];

function Section({ name, lang, children }: { name: keyof typeof LABELS; lang: Lang; children: ReactNode }) {
  return (
    <section>
      <h2>{LABELS[name][lang]}</h2>
      {children}
    </section>
  );
}

/** Formulas come with or without $ marks, sometimes around one half only. */
function asMath(value: string): string {
  const bare = value.replace(/\$/g, "").trim();
  return /[Ѐ-ӿ]/.test(bare) ? value : `$${bare}$`;
}

function Bullets({ name, lang, items, ordered }: { name: keyof typeof LABELS; lang: Lang; items: string[]; ordered?: boolean }) {
  if (items.length === 0) return null;
  const List = ordered ? "ol" : "ul";
  return (
    <Section name={name} lang={lang}>
      <List className="lesson-list">{items.map((item, i) => <li key={i}><MathText text={item} /></li>)}</List>
    </Section>
  );
}

function Code({ children }: { children: string }) {
  return <pre><code>{children}</code></pre>;
}

/** Each stage with the minutes it runs from and to, under a bar drawn to scale. */
function Stages({ stages, lang }: { stages: Dict[]; lang: Lang }) {
  const rows: { name: string; activity: string; minutes: number; from: number }[] = [];
  let clock = 0;
  for (const s of stages) {
    const minutes = Math.max(0, Number(s.minutes) || 0);
    const row = { name: text(s.stage), activity: text(s.activity), minutes, from: clock };
    if (!row.name && !row.activity) continue;
    rows.push(row);
    clock += minutes;
  }
  if (rows.length === 0) return null;
  const timed = rows.every((r) => r.minutes > 0);

  return (
    <Section name="lesson_stages" lang={lang}>
      {timed && (
        <div className="lesson-time" aria-hidden>
          {rows.map((r, i) => <span key={i} style={{ flexGrow: r.minutes }}>{r.minutes}</span>)}
        </div>
      )}
      <ol className="lesson-stages">
        {rows.map((r, i) => (
          <li key={i}>
            <span className="lesson-stages__time">
              {timed ? `${r.from}–${r.from + r.minutes} ${MINUTES[lang]}` : r.minutes ? `${r.minutes} ${MINUTES[lang]}` : ""}
            </span>
            <div>
              {r.name && <p className="lesson-stages__name"><MathText text={r.name} /></p>}
              {r.activity && <p><MathText text={r.activity} /></p>}
            </div>
          </li>
        ))}
      </ol>
    </Section>
  );
}

function Visuals({ content, at }: { content: Content; at: (position: string) => boolean }) {
  return dicts(content.visual_blocks)
    .filter((b) => at(text(b.position_after)))
    .map((b, i) => <VisualBlockRenderer key={i} block={b as unknown as VisualBlock} />);
}

function ConceptCards({ cards, lang }: { cards: Dict[]; lang: Lang }) {
  if (cards.length === 0) return null;
  return (
    <Section name="concept_cards" lang={lang}>
      {cards.map((c, i) => {
        const table = Array.isArray(c.table) ? c.table.filter((r): r is unknown[] => Array.isArray(r)) : [];
        return (
          <div key={i} className="lesson-item">
            <p className="lesson-item__title"><MathText text={text(c.title)} />{text(c.tag) && <code>{text(c.tag)}</code>}</p>
            {table.length > 0 && (
              <div className="overflow-x-auto">
                <table>
                  <thead><tr>{table[0].map((cell, ci) => <th key={ci}><MathText text={text(cell)} /></th>)}</tr></thead>
                  <tbody>
                    {table.slice(1).map((row, ri) => (
                      <tr key={ri}>{row.map((cell, ci) => <td key={ci}><MathText text={text(cell)} /></td>)}</tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
            {text(c.note) && <p className="lesson-note"><MathText text={text(c.note)} /></p>}
          </div>
        );
      })}
    </Section>
  );
}

/** Tasks with a solution or an answer, numbered. */
function Tasks({ name, items, lang, splitCode }: {
  name: "worked_examples" | "practice_problems" | "quick_check";
  items: Dict[];
  lang: Lang;
  splitCode: (value: string) => { kind: "text" | "code"; value: string }[];
}) {
  const rows = items.filter((w) => text(w.problem) || text(w.question));
  if (rows.length === 0) return null;
  return (
    <Section name={name} lang={lang}>
      <ol className="lesson-tasks">
        {rows.map((w, i) => {
          const code = text(w.code);
          const answer = text(w.answer);
          return (
            <li key={i}>
              {splitCode(text(w.problem) || text(w.question)).map((p, pi) =>
                p.kind === "code" ? <Code key={pi}>{p.value}</Code> : <p key={pi} className="lesson-tasks__question"><MathText text={p.value} /></p>)}
              {code && <Code>{code}</Code>}
              {[text(w.solution), text(w.explanation)].filter(Boolean).flatMap(splitCode).map((p, pi) =>
                p.kind === "code"
                  ? (p.value === code ? null : <Code key={pi}>{p.value}</Code>)
                  : <p key={pi}><MathText text={p.value} /></p>)}
              {answer && <p className="lesson-tasks__answer"><b>{ANSWER[lang]}:</b> <MathText text={answer} /></p>}
            </li>
          );
        })}
      </ol>
    </Section>
  );
}

/** "5 — ...; 4 — ...; 3 — ..." reads better as one line per mark. */
function Assessment({ value, lang }: { value: string; lang: Lang }) {
  if (!value) return null;
  const marks = value.split(/[;.\n]\s*(?=[«"]?[2-5][»"]?\s*[—–-]\s)/).map((part) => part.trim().replace(/;$/, ""));
  const rows = marks.map((m) => m.match(/^[«"]?([2-5])[»"]?\s*[—–-]\s*([\s\S]+)$/));
  return (
    <Section name="assessment" lang={lang}>
      {rows.length > 1 && rows.every(Boolean) ? (
        <dl className="lesson-marks">
          {rows.map((r, i) => <div key={i}><dt>{r![1]}</dt><dd><MathText text={r![2]} /></dd></div>)}
        </dl>
      ) : <p><MathText text={value} /></p>}
    </Section>
  );
}

export function LessonIntro({ content, lang }: { content: Content; lang: Lang }) {
  const objective = text(content.objective);
  return (
    <>
      {objective && <Section name="objective" lang={lang}><p><MathText text={objective} /></p></Section>}
      <Bullets name="lecture_plan" lang={lang} items={strings(content.lecture_plan)} ordered />
    </>
  );
}

export function LessonSlot({ slot, content, lang, splitCode }: {
  slot: SlotName;
  content: Content;
  lang: Lang;
  splitCode: (value: string) => { kind: "text" | "code"; value: string }[];
}) {
  if (slot === "stages") return <Stages stages={dicts(content.lesson_stages)} lang={lang} />;
  if (slot === "concepts") {
    return (
      <>
        <Visuals content={content} at={(p) => p === "key_concepts"} />
        <Bullets name="key_terms" lang={lang} items={strings(content.key_terms)} />
      </>
    );
  }
  if (slot === "check") {
    return (
      <>
        <Tasks name="practice_problems" items={dicts(content.practice_problems)} lang={lang} splitCode={splitCode} />
        <Tasks name="quick_check" items={dicts(content.quick_check)} lang={lang} splitCode={splitCode} />
      </>
    );
  }
  const formulas = dicts(content.formulas).filter((f) => text(f.formula));
  const codeBlocks = dicts(content.code_blocks).filter((b) => text(b.code));
  return (
    <>
      <Visuals content={content} at={(p) => p !== "key_concepts"} />
      <Bullets name="key_ideas" lang={lang} items={strings(content.key_ideas)} />
      {formulas.length > 0 && (
        <Section name="formulas" lang={lang}>
          <dl className="lesson-formulas">
            {formulas.map((f, i) => (
              <div key={i}><dt><MathText text={asMath(text(f.formula))} /></dt><dd><MathText text={text(f.explanation)} /></dd></div>
            ))}
          </dl>
        </Section>
      )}
      <ConceptCards cards={dicts(content.concept_cards)} lang={lang} />
      {codeBlocks.length > 0 && (
        <Section name="code_blocks" lang={lang}>
          {codeBlocks.map((b, i) => (
            <div key={i} className="lesson-item">
              <Code>{text(b.code)}</Code>
              {text(b.explanation) && <p className="lesson-note"><MathText text={text(b.explanation)} /></p>}
            </div>
          ))}
        </Section>
      )}
      <Tasks name="worked_examples" items={dicts(content.worked_examples)} lang={lang} splitCode={splitCode} />
      <Bullets name="real_life_examples" lang={lang} items={strings(content.real_life_examples)} />
    </>
  );
}

export function LessonOutro({ content, lang }: { content: Content; lang: Lang }) {
  return (
    <>
      <Assessment value={text(content.assessment)} lang={lang} />
      <Bullets name="teacher_tips" lang={lang} items={strings(content.teacher_tips)} />
      <Bullets name="references" lang={lang} items={strings(content.references)} ordered />
    </>
  );
}
