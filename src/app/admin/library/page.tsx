"use client";

import { useCallback, useEffect, useState } from "react";
import { Eye, EyeOff, Plus, Trash2 } from "lucide-react";
import { ApiError } from "@/lib/api";
import { adminLibraryApi, type LibraryResourceOut } from "@/lib/admin-library-api";
import { CLASSES, SUBJECTS } from "@/lib/material-types";
import { AdminPage, Badge, Confirm, Dialog, FIELD, ListState, MessageLine, PAGE_SIZE, Pager, Panel, PRIMARY, SearchField, Tabs, type Message } from "@/components/admin/ui";

const DOC_TYPES: Record<string, string> = {
  guide: "Руководство", plan: "План", instruction: "Инструкция", regulation: "Закон, положение",
  standard: "Стандарт", test: "Тест, олимпиада", admin: "Административный", misc: "Другое",
};
type Category = "book" | "other";
const errorText = (err: unknown, fallback: string) => (err instanceof ApiError ? err.message : fallback);

function fileSize(bytes: number): string {
  const mb = bytes / (1024 * 1024);
  return mb >= 1 ? `${mb.toFixed(1)} МБ` : `${Math.max(1, Math.round(bytes / 1024))} КБ`;
}

function AddFile({ onAdded, onClose }: { onAdded: (item: LibraryResourceOut) => void; onClose: () => void }) {
  const [file, setFile] = useState<File | null>(null);
  const [title, setTitle] = useState("");
  const [category, setCategory] = useState<Category>("book");
  const [subject, setSubject] = useState("");
  const [grade, setGrade] = useState("");
  const [docType, setDocType] = useState("");
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState<Message>(null);

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    if (!file) return;
    setBusy(true);
    setMessage(null);
    try {
      onAdded(await adminLibraryApi.create(file, {
        title: title.trim(), category,
        subject: category === "book" ? subject || undefined : undefined,
        grade: category === "book" ? grade || undefined : undefined,
        doc_type: category === "other" ? docType || undefined : undefined,
      }));
    } catch (err) {
      setMessage({ ok: false, text: errorText(err, "Не удалось загрузить файл") });
      setBusy(false);
    }
  }

  return (
    <Dialog title="Добавить файл" onClose={onClose}>
      <MessageLine message={message} />
      <form onSubmit={submit} className="space-y-3">
        <input type="file" required aria-label="Файл" className={`${FIELD} file:mr-3 file:rounded-md file:border-0 file:bg-surface-muted file:px-3 file:py-1.5 file:text-sm file:font-medium`}
          onChange={(e) => { const next = e.target.files?.[0] ?? null; setFile(next); if (next && !title) setTitle(next.name.replace(/\.[^.]+$/, "")); }} />
        <input required value={title} onChange={(e) => setTitle(e.target.value)} placeholder="Название" aria-label="Название" className={FIELD} />
        <div className="flex"><Tabs<Category> value={category} onChange={setCategory} options={[{ value: "book", label: "Учебник" }, { value: "other", label: "Другой документ" }]} /></div>
        {category === "book" ? (
          <div className="grid grid-cols-2 gap-2">
            <select value={subject} onChange={(e) => setSubject(e.target.value)} aria-label="Предмет" className={FIELD}>
              <option value="">Предмет</option>{SUBJECTS.map((s) => <option key={s}>{s}</option>)}
            </select>
            <select value={grade} onChange={(e) => setGrade(e.target.value)} aria-label="Класс" className={FIELD}>
              <option value="">Класс</option>{CLASSES.map((c) => <option key={c}>{c}</option>)}
            </select>
          </div>
        ) : (
          <select value={docType} onChange={(e) => setDocType(e.target.value)} aria-label="Вид документа" className={FIELD}>
            <option value="">Вид документа</option>{Object.entries(DOC_TYPES).map(([value, label]) => <option key={value} value={value}>{label}</option>)}
          </select>
        )}
        <div className="flex justify-end pt-1"><button type="submit" disabled={busy || !file || !title.trim()} className={PRIMARY}>{busy ? "Загрузка…" : "Добавить"}</button></div>
      </form>
    </Dialog>
  );
}

export default function AdminLibraryPage() {
  const [items, setItems] = useState<LibraryResourceOut[] | null>(null);
  const [q, setQ] = useState("");
  const [category, setCategory] = useState<Category | "">("");
  const [offset, setOffset] = useState(0);
  const [adding, setAdding] = useState(false);
  const [removing, setRemoving] = useState<LibraryResourceOut | null>(null);
  const [busyId, setBusyId] = useState<string | null>(null);
  const [message, setMessage] = useState<Message>(null);

  const load = useCallback(async (isCurrent: () => boolean) => {
    try {
      const rows = await adminLibraryApi.list({ q: q.trim() || undefined, category: category || undefined });
      if (isCurrent()) setItems(rows);
    } catch (err) {
      if (!isCurrent()) return;
      setItems((prev) => prev ?? []);
      setMessage({ ok: false, text: errorText(err, "Не удалось загрузить список") });
    }
  }, [q, category]);

  useEffect(() => {
    let current = true;
    const timer = setTimeout(() => load(() => current), 250);
    return () => { current = false; clearTimeout(timer); };
  }, [load]);

  async function togglePublished(item: LibraryResourceOut) {
    setBusyId(item.id);
    try {
      const saved = await adminLibraryApi.update(item.id, { is_published: !item.is_published });
      setItems((prev) => prev && prev.map((x) => (x.id === saved.id ? saved : x)));
    } catch (err) {
      setMessage({ ok: false, text: errorText(err, "Не удалось обновить") });
    } finally {
      setBusyId(null);
    }
  }

  async function remove(item: LibraryResourceOut) {
    setBusyId(item.id);
    try {
      await adminLibraryApi.remove(item.id);
      setItems((prev) => prev && prev.filter((x) => x.id !== item.id));
      setMessage({ ok: true, text: `Удалён: ${item.title}` });
    } catch (err) {
      setMessage({ ok: false, text: errorText(err, "Не удалось удалить") });
    } finally {
      setBusyId(null);
      setRemoving(null);
    }
  }

  return (
    <AdminPage title="Библиотека" subtitle={items ? `Файлов: ${items.length}` : " "}
      action={<button type="button" onClick={() => setAdding(true)} className={PRIMARY}><Plus className="h-4 w-4" /> Добавить файл</button>}>
      <MessageLine message={message} />
      <div className="mb-3 flex flex-wrap items-center gap-2">
        <SearchField value={q} onChange={(v) => { setQ(v); setOffset(0); }} placeholder="Поиск по названию" />
        <Tabs<Category | ""> value={category} onChange={(v) => { setCategory(v); setOffset(0); }}
          options={[{ value: "", label: "Все" }, { value: "book", label: "Учебники" }, { value: "other", label: "Документы" }]} />
      </div>
      <Panel>
        {!items?.length ? <ListState loading={!items} empty="Ничего не найдено" /> : (
          <ul className="divide-y divide-border-light">
            {items.slice(offset, offset + PAGE_SIZE).map((item) => (
              <li key={item.id} className="flex items-center gap-3 py-2 pl-4 pr-2 text-sm">
                <span className="min-w-0 flex-1">
                  <span className={`block truncate font-medium ${item.is_published ? "text-text-primary" : "text-text-tertiary"}`}>{item.title}</span>
                  <span className="block truncate text-xs text-text-tertiary">
                    {(item.category === "book" ? ["Учебник", item.subject, item.grade] : [DOC_TYPES[item.doc_type ?? ""] ?? "Документ"]).filter(Boolean).join(" · ")} · {fileSize(item.size_bytes)}
                  </span>
                </span>
                {!item.is_published && <Badge>скрыт</Badge>}
                <span className="flex shrink-0">
                  <button type="button" onClick={() => togglePublished(item)} disabled={busyId === item.id}
                    aria-label={`${item.is_published ? "Скрыть с сайта" : "Показать на сайте"}: ${item.title}`} title={item.is_published ? "Скрыть с сайта" : "Показать на сайте"}
                    className="grid h-9 w-9 place-items-center rounded-lg text-text-secondary transition hover:bg-surface-muted disabled:opacity-50">
                    {item.is_published ? <Eye className="h-4 w-4" /> : <EyeOff className="h-4 w-4" />}
                  </button>
                  <button type="button" onClick={() => setRemoving(item)} disabled={busyId === item.id} aria-label={`Удалить: ${item.title}`} title="Удалить"
                    className="grid h-9 w-9 place-items-center rounded-lg text-text-tertiary transition hover:bg-red-50 hover:text-red-700 disabled:opacity-50">
                    <Trash2 className="h-4 w-4" />
                  </button>
                </span>
              </li>
            ))}
          </ul>
        )}
        <Pager offset={offset} total={items?.length ?? 0} onChange={(v) => { setOffset(v); window.scrollTo({ top: 0 }); }} />
      </Panel>
      {adding && <AddFile onClose={() => setAdding(false)} onAdded={(item) => { setAdding(false); setItems((prev) => [item, ...(prev ?? [])]); setMessage({ ok: true, text: `Добавлен: ${item.title}` }); }} />}
      {removing && (
        <Confirm title="Удалить файл?" busy={busyId === removing.id} action="Удалить" onClose={() => setRemoving(null)} onConfirm={() => remove(removing)}
          text={`«${removing.title}» пропадёт из библиотеки на сайте. Если файл нужно только спрятать, нажмите на значок глаза.`} />
      )}
    </AdminPage>
  );
}
