"use client";

import { useEditor, EditorContent, type JSONContent } from "@tiptap/react";
import { Extension, Node } from "@tiptap/core";
import { Plugin } from "@tiptap/pm/state";
import { Decoration, DecorationSet } from "@tiptap/pm/view";
import type { Node as DocNode } from "@tiptap/pm/model";
import StarterKit from "@tiptap/starter-kit";
import { renderToString } from "katex";
import { useEffect, useLayoutEffect, useRef, useState, type ReactNode, type RefObject } from "react";
import { createPortal } from "react-dom";
import { ChevronDown, Loader2, Redo2, Undo2 } from "lucide-react";
import { useT } from "@/lib/i18n";
import { LessonIntro, LessonOutro, LessonSlot, type Lang, type SlotName } from "./konspekt/LessonSections";

/* Fields that are plain prose/lists in the konspekt+lektsiya content schema
 * (see backend/app/ai_service.py's RETURN JSON) and therefore safe to show
 * as one continuous, freely-editable rich-text document. Everything else
 * (lesson_stages, quick_check, formulas, concept_cards with tables,
 * code_blocks, visual_blocks, worked_examples) is genuinely structured data
 * — editing it as free text and parsing it back would risk silently
 * corrupting it — so those are shown read-only (konspekt/LessonSections),
 * between the text sections they belong to. Saving NEVER
 * rebuilds the whole content object: it only overwrites the specific keys
 * below, so every field this component doesn't know about passes through
 * completely untouched. */
const LIST_FIELDS = ["objectives", "competencies", "key_concepts", "tools", "group_work", "important_notes", "homework"] as const;
const PROSE_FIELDS = ["main_content", "consolidation", "summary"] as const;
type ListField = (typeof LIST_FIELDS)[number];
type ProseField = (typeof PROSE_FIELDS)[number];

const LABELS: Record<ListField | ProseField, Record<Lang, string>> = {
  objectives: { ru: "Цели урока", tg: "Мақсадҳои дарс", en: "Lesson objectives" },
  competencies: { ru: "Компетенции", tg: "Салоҳиятҳо", en: "Competencies" },
  key_concepts: { ru: "Ключевые понятия", tg: "Мафҳумҳои асосӣ", en: "Key concepts" },
  tools: { ru: "Материалы", tg: "Мавод", en: "Materials" },
  group_work: { ru: "Групповая работа", tg: "Кори гурӯҳӣ", en: "Group work" },
  important_notes: { ru: "Важные замечания", tg: "Қайдҳои муҳим", en: "Important notes" },
  homework: { ru: "Домашнее задание", tg: "Вазифаи хонагӣ", en: "Homework" },
  main_content: { ru: "Основное содержание", tg: "Мазмуни асосӣ", en: "Main content" },
  consolidation: { ru: "Закрепление", tg: "Мустаҳкамкунӣ", en: "Consolidation" },
  summary: { ru: "Итог", tg: "Хулоса", en: "Summary" },
};

const FIELD_ORDER: (ListField | ProseField)[] = [
  "objectives", "competencies", "key_concepts", "main_content", "tools",
  "group_work", "consolidation", "summary", "important_notes", "homework",
];

/* Where each read-only group stands: after the first of these sections that the
 * document still has. */
const SLOTS: Record<SlotName, (ListField | ProseField)[]> = {
  stages: ["competencies", "objectives"],
  concepts: ["key_concepts"],
  main: ["main_content", "key_concepts"],
  check: ["consolidation", "group_work", "tools", "main_content"],
};
const SLOT_NAMES = Object.keys(SLOTS) as SlotName[];

/** Puts the slot elements between the sections and marks the term in "term:
 *  meaning" items. Both are display only: the saved text does not change. */
function lessonLayout(lk: Lang, slots: Record<SlotName, HTMLElement>) {
  const fieldOf = new Map([...LIST_FIELDS, ...PROSE_FIELDS].map((key) => [LABELS[key][lk], key]));

  function decorate(doc: DocNode): DecorationSet {
    const ends = new Map<string, number>();
    const decorations: Decoration[] = [];
    let current: string | undefined;
    doc.forEach((node, offset) => {
      if (node.type.name === "heading") current = fieldOf.get(node.textContent.trim()) ?? current;
      if (!current) return;
      ends.set(current, offset + node.nodeSize);
      if (current !== "key_concepts" && current !== "group_work") return;
      node.descendants((child, pos) => {
        if (child.type.name !== "listItem") return true;
        const first = child.firstChild?.firstChild;
        const colon = first?.isText ? (first.text ?? "").indexOf(":") : -1;
        const from = offset + 1 + pos + 2;
        if (colon > 0 && colon < 60) decorations.push(Decoration.inline(from, from + colon + 1, { class: "lesson-term" }));
        return false;
      });
    });
    SLOT_NAMES.forEach((name, i) => {
      const after = SLOTS[name].find((key) => ends.has(key));
      const pos = after ? ends.get(after)! : name === "stages" ? 0 : doc.content.size;
      decorations.push(Decoration.widget(pos, slots[name], { key: name, side: i - SLOT_NAMES.length, ignoreSelection: true, stopEvent: () => true }));
    });
    return DecorationSet.create(doc, decorations);
  }

  return Extension.create({
    name: "lessonLayout",
    addProseMirrorPlugins() {
      const plugin: Plugin<DecorationSet> = new Plugin<DecorationSet>({
        state: {
          init: (_, state) => decorate(state.doc),
          apply: (tr, old) => (tr.docChanged ? decorate(tr.doc) : old),
        },
        props: { decorations: (state) => plugin.getState(state) },
      });
      return [plugin];
    },
  });
}

function langKey(language?: string): Lang {
  if (language === "Таджикский") return "tg";
  if (language === "Английский") return "en";
  return "ru";
}

function escapeHtml(s: string): string {
  return s.replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;");
}

function escapeAttribute(s: string): string {
  return escapeHtml(s).replace(/"/g, "&quot;");
}

function mathMarkup(text: string): string {
  const source = String(text ?? "");
  const mathPattern = /\$\$([\s\S]*?)\$\$|\$([^$\n]+?)\$|\\\(([\s\S]*?)\\\)/g;
  let html = "";
  let lastIndex = 0;

  for (const match of source.matchAll(mathPattern)) {
    const full = match[0];
    const index = match.index ?? 0;
    const expression = (match[1] ?? match[2] ?? match[3] ?? "").trim();
    html += escapeHtml(source.slice(lastIndex, index));
    if (!expression) {
      html += escapeHtml(full);
    } else {
      html += `<span data-inline-math="${escapeAttribute(expression)}"></span>`;
    }
    lastIndex = index + full.length;
  }

  return html + escapeHtml(source.slice(lastIndex));
}

const InlineMath = Node.create({
  name: "inlineMath",
  group: "inline",
  inline: true,
  atom: true,
  selectable: false,
  addAttributes() {
    // The formula sits in data-inline-math; without this it is read as empty
    // and the next save writes it back as "$$".
    return { source: { default: "", parseHTML: (el) => el.getAttribute("data-inline-math") ?? "" } };
  },
  parseHTML() {
    return [{ tag: "span[data-inline-math]" }];
  },
  renderHTML({ node }) {
    const source = String(node.attrs.source ?? "");
    return ["span", { class: "inline-math", "data-inline-math": source }, source];
  },
  addNodeView() {
    return ({ node }) => {
      const source = String(node.attrs.source ?? "");
      const dom = document.createElement("span");
      dom.className = "inline-math";
      dom.setAttribute("data-inline-math", source);
      try {
        dom.innerHTML = renderToString(source, {
          displayMode: false,
          throwOnError: false,
          output: "htmlAndMathml",
        });
      } catch {
        dom.textContent = source;
      }
      return { dom };
    };
  },
});

function looksLikeCodeLine(line: string): boolean {
  const value = line.trim();
  if (!value) return false;
  // \S+\( (no space before the paren) catches real calls like "print(" or
  // "foo(" without also matching an ordinary parenthetical aside in prose
  // ("Энергия (аз грекӣ...)" has a space before "(" and must stay prose).
  return /^(?:def\b|class\b|import\b|from\b|return\b|if\b|elif\b|else\s*:|for\b|while\b|try\s*:|except\b|with\b|print\s*\(|#|\S+\s*(?:=|\+=|-=|\*=|\/=)|\S+\()/i.test(value);
}

function renderTextWithCode(text: string): string {
  const lines = text.trim().split(/\r?\n/);
  const chunks: string[] = [];
  let proseLines: string[] = [];
  let codeLines: string[] = [];

  const flushProse = () => {
    const value = proseLines.join(" ").trim();
    if (value) chunks.push(`<p>${mathMarkup(value)}</p>`);
    proseLines = [];
  };
  const flushCode = () => {
    const value = codeLines.join("\n").trim();
    if (value) chunks.push(`<pre><code>${escapeHtml(value)}</code></pre>`);
    codeLines = [];
  };

  for (const line of lines) {
    const split = splitExampleText(line);
    if (split.code) {
      if (split.text) proseLines.push(split.text);
      flushProse();
      codeLines.push(split.code);
      continue;
    }

    if (looksLikeCodeLine(line) || (codeLines.length > 0 && /^\s+/.test(line))) {
      flushProse();
      codeLines.push(line);
    } else {
      flushCode();
      proseLines.push(line);
    }
  }

  flushCode();
  flushProse();
  return chunks.join("");
}

function isListField(key: string): key is ListField {
  return (LIST_FIELDS as readonly string[]).includes(key);
}

function buildInitialHtml(content: Record<string, unknown>, lk: Lang): string {
  let html = "";
  for (const key of FIELD_ORDER) {
    const val = content[key];
    if (isListField(key)) {
      const items = Array.isArray(val) ? val.filter((v): v is string => typeof v === "string" && v.trim().length > 0) : [];
      if (!items.length) continue;
      html += `<h2>${escapeHtml(LABELS[key][lk])}</h2><ul>${items.map((i) => `<li>${mathMarkup(i)}</li>`).join("")}</ul>`;
    } else {
      const text = typeof val === "string" ? val.trim() : "";
      if (!text) continue;
      html += `<h2>${escapeHtml(LABELS[key][lk])}</h2>`;
      html += text.split(/\n{2,}/).map(renderTextWithCode).join("");
    }
  }
  return html || "<p></p>";
}

function nodeText(node: JSONContent): string {
  if (node.type === "text") return node.text ?? "";
  if (node.type === "inlineMath") return `$${String(node.attrs?.source ?? "")}$`;
  if (!node.content) return "";
  return node.content.map(nodeText).join("");
}

function splitExampleText(value: string): { text: string; code: string | null } {
  const marker = value.match(/\s+[—-]\s+(?=(?:def\b|import\b|from\b|return\b|print\s*\(|#|[A-Za-z_]\w*\s*=))/i);
  if (!marker || marker.index == null) return { text: value.trim(), code: null };
  return {
    text: value.slice(0, marker.index).trim(),
    code: value.slice(marker.index + marker[0].length).trim() || null,
  };
}

type ExamplePart = { kind: "text" | "code"; value: string };

function splitExampleValue(value: string): ExamplePart[] {
  const trimmed = value.trim();
  if (!trimmed) return [];

  const split = splitExampleText(trimmed);
  if (split.code) {
    return [
      ...(split.text ? [{ kind: "text" as const, value: split.text }] : []),
      { kind: "code", value: split.code },
    ];
  }

  const lines = trimmed.split(/\r?\n/).filter((line) => line.trim().length > 0);
  if (lines.length > 0 && lines.every(looksLikeCodeLine)) {
    return [{ kind: "code", value: trimmed }];
  }

  return [{ kind: "text", value: trimmed }];
}

function parseDocToFields(doc: JSONContent, lk: Lang): Partial<Record<ListField | ProseField, string | string[]>> {
  const reverseLabel: Record<string, ListField | ProseField> = {};
  for (const key of [...LIST_FIELDS, ...PROSE_FIELDS]) reverseLabel[LABELS[key][lk]] = key;

  const result: Partial<Record<ListField | ProseField, string | string[]>> = {};
  let currentField: ListField | ProseField | null = null;
  let prose: string[] = [];
  let list: string[] = [];

  function flush() {
    if (!currentField) return;
    result[currentField] = isListField(currentField) ? list : prose.join("\n\n");
    prose = [];
    list = [];
  }

  for (const node of doc.content ?? []) {
    if (node.type === "heading") {
      // Only a heading whose text matches a known section label starts a
      // new field. A heading the user typed themselves (any other text, or
      // any other level) does NOT reset currentField — otherwise it would
      // silently orphan every paragraph after it, since text under an
      // unrecognised heading would never get attached to any saved field.
      const matched = reverseLabel[nodeText(node).trim()];
      if (matched) {
        flush();
        currentField = matched;
      } else if (currentField && !isListField(currentField)) {
        const text = nodeText(node).trim();
        if (text) prose.push(text);
      }
    } else if (node.type === "paragraph") {
      const text = nodeText(node).trim();
      if (currentField && text) (isListField(currentField) ? list : prose).push(text);
    } else if (node.type === "bulletList" || node.type === "orderedList") {
      for (const li of node.content ?? []) {
        const text = nodeText(li).trim();
        if (currentField && text) (isListField(currentField) ? list : prose).push(text);
      }
    } else if (node.type === "codeBlock") {
      const text = nodeText(node).trim();
      if (currentField && !isListField(currentField) && text) prose.push(text);
    }
  }
  flush();
  return result;
}

/** A one-line field that grows with its text instead of cutting it off. */
function AutoText({ value, onChange, className, readOnly, label }: {
  value: string;
  onChange: (value: string) => void;
  className: string;
  readOnly: boolean;
  label: string;
}) {
  const ref = useRef<HTMLTextAreaElement>(null);
  useLayoutEffect(() => {
    const el = ref.current;
    if (!el) return;
    const fit = () => {
      el.style.height = "0";
      el.style.height = `${el.scrollHeight}px`;
    };
    fit();
    let width = el.clientWidth;
    const observer = new ResizeObserver(() => {
      if (el.clientWidth === width) return;
      width = el.clientWidth;
      fit();
    });
    observer.observe(el);
    return () => observer.disconnect();
  }, [value]);
  return (
    <textarea
      ref={ref}
      rows={1}
      value={value}
      aria-label={label}
      readOnly={readOnly}
      onChange={(e) => onChange(e.target.value.replace(/\n/g, " "))}
      className={className}
    />
  );
}

/** The sections of the lesson, to jump between them. */
function Outline({ sheet, version }: { sheet: RefObject<HTMLElement | null>; version: unknown }) {
  const [items, setItems] = useState<string[]>([]);
  const [active, setActive] = useState(0);
  const [open, setOpen] = useState(false); // small screens only; the wide layout always shows the list
  const t = useT();
  const headings = () => [...(sheet.current?.querySelectorAll<HTMLElement>("h2") ?? [])].filter((h) => h.textContent?.trim());

  useEffect(() => {
    let frame = 0;
    const read = () => {
      frame = 0;
      const all = headings();
      const names = all.map((h) => h.textContent!.trim());
      setItems((old) => (old.length === names.length && old.every((n, i) => n === names[i]) ? old : names));
      const atEnd = window.innerHeight + window.scrollY >= document.documentElement.scrollHeight - 4;
      const passed = all.filter((h) => h.getBoundingClientRect().top < 140).length - 1;
      setActive(atEnd && window.scrollY > 0 ? all.length - 1 : Math.max(0, passed));
    };
    const plan = () => { if (!frame) frame = requestAnimationFrame(read); };
    plan();
    const observer = new MutationObserver(plan);
    if (sheet.current) observer.observe(sheet.current, { childList: true, subtree: true, characterData: true });
    window.addEventListener("scroll", plan, { passive: true });
    return () => {
      cancelAnimationFrame(frame);
      observer.disconnect();
      window.removeEventListener("scroll", plan);
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [version]);

  return (
    <nav className="document-outline">
      {items.length > 2 && (
        <>
        <button type="button" className="document-outline__toggle" aria-expanded={open} onClick={() => setOpen((v) => !v)}>
          {t("material.contents")}
          <ChevronDown className={`h-4 w-4 transition-transform ${open ? "rotate-180" : ""}`} aria-hidden />
        </button>
        <ol className={open ? "is-open" : undefined}>
          {items.map((name, i) => (
            <li key={i}>
              <button type="button" aria-current={i === active ? "true" : undefined}
                onClick={() => {
                  setOpen(false);
                  // After the list has closed, so the page no longer shifts.
                  const smooth = !window.matchMedia("(prefers-reduced-motion: reduce)").matches;
                  setTimeout(() => headings()[i]?.scrollIntoView({ block: "start", behavior: smooth ? "smooth" : "auto" }), 50);
                }}>
                {name}
              </button>
            </li>
          ))}
        </ol>
        </>
      )}
    </nav>
  );
}

export default function DocumentEditor({
  content,
  editable,
  onSave,
  meta,
  renderHeader,
}: {
  content: Record<string, unknown>;
  editable: boolean;
  onSave: (patch: Record<string, unknown>) => Promise<void>;
  /** Subject and grade, shown under the title together with the duration. */
  meta: string[];
  /** The page's top bar; it receives the undo/redo buttons and the save state. */
  renderHeader: (controls: ReactNode) => ReactNode;
}) {
  const t = useT();
  const lk = langKey(typeof content.language === "string" ? content.language : undefined);
  const [title, setTitle] = useState(typeof content.title === "string" ? content.title : "");
  const [subtitle, setSubtitle] = useState(typeof content.subtitle === "string" ? content.subtitle : "");
  const [saveState, setSaveState] = useState<"idle" | "saving" | "saved">("idle");
  const saveTimer = useRef<ReturnType<typeof setTimeout> | null>(null);
  const skipNextLoad = useRef(false);

  const sheetRef = useRef<HTMLElement>(null);
  // Real elements that the editor keeps between its sections; React fills them.
  const [slots] = useState(() => Object.fromEntries(SLOT_NAMES.map((name) => {
    const el = document.createElement("div");
    el.className = "document-structured-content";
    return [name, el];
  })) as unknown as Record<SlotName, HTMLElement>);

  const [extensions] = useState(() => [
    // Only text and structure are saved (parseDocToFields), so marks such as
    // bold are switched off: they would vanish on the next open.
    StarterKit.configure({ bold: false, italic: false, strike: false, code: false, blockquote: false, horizontalRule: false }),
    InlineMath,
    lessonLayout(lk, slots),
  ]);

  const editor = useEditor({
    extensions,
    content: buildInitialHtml(content, lk),
    editable,
    immediatelyRender: false,
    editorProps: {
      attributes: {
        class: "prose-doc focus:outline-none",
      },
    },
    onUpdate: () => scheduleSave(),
  });

  function scheduleSave() {
    if (!editable) return;
    setSaveState("saving");
    if (saveTimer.current) clearTimeout(saveTimer.current);
    saveTimer.current = setTimeout(doSave, 1200);
  }

  async function doSave() {
    if (!editor) return;
    const parsed = parseDocToFields(editor.getJSON(), lk);
    const patch: Record<string, unknown> = { title, subtitle, ...parsed };
    // Any known field with no heading left in the doc means the user
    // deleted that whole section on purpose — clear it rather than leaving
    // a stale value the editor no longer shows.
    for (const key of [...LIST_FIELDS, ...PROSE_FIELDS]) {
      if (!(key in parsed)) patch[key] = isListField(key) ? [] : "";
    }
    skipNextLoad.current = true;
    await onSave(patch);
    setSaveState("saved");
  }

  // Reload the editor's document only when switching to genuinely different
  // content (a different material, or an undo/chat-edit from elsewhere) —
  // not after our own save round-trips back through props.
  useEffect(() => {
    if (skipNextLoad.current) {
      skipNextLoad.current = false;
      return;
    }
    if (!editor) return;
    // The editor is an external TipTap instance; these values mirror its
    // loaded document when the material changes.
    // eslint-disable-next-line react-hooks/set-state-in-effect
    setTitle(typeof content.title === "string" ? content.title : "");
    setSubtitle(typeof content.subtitle === "string" ? content.subtitle : "");
    editor.commands.setContent(buildInitialHtml(content, lk));
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [JSON.stringify(content), editor]);

  useEffect(() => () => {
    if (saveTimer.current) clearTimeout(saveTimer.current);
  }, []);

  const duration = typeof content.duration === "string" ? content.duration.trim() : "";
  const controls = editable && (
    <>
      <span role="status" className="document-workspace__state">
        {saveState === "saving" && (<><Loader2 className="h-3 w-3 animate-spin" />{t("material.saving")}</>)}
        {saveState === "saved" && t("material.saved")}
      </span>
      {/* preventDefault on mousedown keeps the cursor inside the text. */}
      <button type="button" className="document-workspace__icon" title={t("material.undo")} aria-label={t("material.undo")}
        onMouseDown={(e) => e.preventDefault()} onClick={() => editor?.chain().focus().undo().run()}>
        <Undo2 className="h-4 w-4" />
      </button>
      <button type="button" className="document-workspace__icon" title={t("material.redo")} aria-label={t("material.redo")}
        onMouseDown={(e) => e.preventDefault()} onClick={() => editor?.chain().focus().redo().run()}>
        <Redo2 className="h-4 w-4" />
      </button>
    </>
  );

  return (
    <>
      {renderHeader(controls)}
      <div className="document-layout">
      <Outline sheet={sheetRef} version={editor} />
      <article ref={sheetRef} className="document-sheet">
        <header className="document-sheet__head">
          <AutoText
            label="Title"
            value={title}
            onChange={(v) => { setTitle(v); scheduleSave(); }}
            readOnly={!editable}
            className="document-sheet__title"
          />
          {subtitle && (
            <AutoText
              label="Subtitle"
              value={subtitle}
              onChange={(v) => { setSubtitle(v); scheduleSave(); }}
              readOnly={!editable}
              className="document-sheet__subtitle"
            />
          )}
          <p className="document-sheet__meta">
            {[...meta, duration].filter(Boolean).map((part) => <span key={part}>{part}</span>)}
          </p>
        </header>

        <div className="document-sheet__body">
          <div className="document-structured-content"><LessonIntro content={content} lang={lk} /></div>
          <EditorContent editor={editor} />
          <div className="document-structured-content"><LessonOutro content={content} lang={lk} /></div>
        </div>
        {SLOT_NAMES.map((name) => createPortal(
          <LessonSlot slot={name} content={content} lang={lk} splitCode={splitExampleValue} />, slots[name], name,
        ))}
      </article>
      </div>
    </>
  );
}
