"use client";

import { useCallback, useEffect, useState } from "react";
import { ApiError } from "@/lib/api";
import { adminLibraryApi, type LibraryResourceOut } from "@/lib/admin-library-api";
import { CLASSES, SUBJECTS } from "@/lib/material-types";

// Deliberately plain, matching today's admin console (see admin/roles/page.tsx).

const DOC_TYPES = [
  { value: "guide", label: "Роҳнамо" },
  { value: "plan", label: "Нақша" },
  { value: "instruction", label: "Дастур" },
  { value: "regulation", label: "Низом/қонун" },
  { value: "standard", label: "Стандарт" },
  { value: "test", label: "Тест/олимпиада" },
  { value: "admin", label: "Маъмурий" },
  { value: "misc", label: "Дигар" },
];

const cell: React.CSSProperties = { border: "1px solid #e5e5e5", padding: "6px 10px", verticalAlign: "top" };
const head: React.CSSProperties = { ...cell, background: "#f3f4f6", textAlign: "left", fontWeight: 600, color: "#374151" };
const input: React.CSSProperties = { border: "1px solid #d1d5db", borderRadius: 6, padding: "5px 8px", fontSize: 13, width: "100%" };
const button: React.CSSProperties = { border: "1px solid #d1d5db", borderRadius: 6, padding: "5px 12px", fontSize: 13, background: "#fff", cursor: "pointer" };

function formatSize(bytes: number): string {
  const mb = bytes / (1024 * 1024);
  return mb >= 1 ? `${mb.toFixed(1)} MB` : `${Math.max(1, Math.round(bytes / 1024))} KB`;
}

export default function AdminLibraryPage() {
  const [items, setItems] = useState<LibraryResourceOut[] | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [q, setQ] = useState("");
  const [busyId, setBusyId] = useState<string | null>(null);

  const [file, setFile] = useState<File | null>(null);
  const [title, setTitle] = useState("");
  const [category, setCategory] = useState<"book" | "other">("book");
  const [subject, setSubject] = useState("");
  const [grade, setGrade] = useState("");
  const [docType, setDocType] = useState("");
  const [submitting, setSubmitting] = useState(false);

  const load = useCallback(() => {
    setError(null);
    adminLibraryApi.list({ q: q || undefined }).then(setItems).catch((err) => {
      setError(err instanceof ApiError ? err.message : "Не удалось загрузить список");
    });
  }, [q]);

  useEffect(() => { load(); }, [load]);

  const handleCreate = async () => {
    if (!file || !title.trim()) {
      setError("Выберите файл и укажите название");
      return;
    }
    setSubmitting(true);
    setError(null);
    try {
      await adminLibraryApi.create(file, {
        title: title.trim(),
        category,
        subject: category === "book" ? subject || undefined : undefined,
        grade: category === "book" ? grade || undefined : undefined,
        doc_type: category === "other" ? docType || undefined : undefined,
      });
      setFile(null);
      setTitle("");
      setSubject("");
      setGrade("");
      setDocType("");
      load();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Не удалось загрузить файл");
    } finally {
      setSubmitting(false);
    }
  };

  const handleTogglePublished = async (item: LibraryResourceOut) => {
    setBusyId(item.id);
    try {
      await adminLibraryApi.update(item.id, { is_published: !item.is_published });
      load();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Не удалось обновить");
    } finally {
      setBusyId(null);
    }
  };

  const handleDelete = async (item: LibraryResourceOut) => {
    if (!confirm(`Удалить "${item.title}"?`)) return;
    setBusyId(item.id);
    try {
      await adminLibraryApi.remove(item.id);
      load();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Не удалось удалить");
    } finally {
      setBusyId(null);
    }
  };

  return (
    <div>
      <h1 style={{ fontSize: 18, fontWeight: 700, marginBottom: 12 }}>Электрон манбалар (библиотека)</h1>

      {error && (
        <div style={{ marginBottom: 12, padding: "8px 12px", background: "#fef2f2", color: "#b91c1c", borderRadius: 6, fontSize: 13 }}>
          {error}
        </div>
      )}

      <section style={{ marginBottom: 20, padding: 12, border: "1px solid #e5e5e5", borderRadius: 8 }}>
        <h2 style={{ fontSize: 14, fontWeight: 600, marginBottom: 8 }}>Добавить файл</h2>
        <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(160px, 1fr))", gap: 8, marginBottom: 8 }}>
          <input type="file" onChange={(e) => setFile(e.target.files?.[0] ?? null)} style={input} />
          <input placeholder="Название" value={title} onChange={(e) => setTitle(e.target.value)} style={input} />
          <select value={category} onChange={(e) => setCategory(e.target.value as "book" | "other")} style={input}>
            <option value="book">Книга (по классу)</option>
            <option value="other">Другой документ</option>
          </select>
          {category === "book" ? (
            <>
              <select value={subject} onChange={(e) => setSubject(e.target.value)} style={input}>
                <option value="">Предмет (необязательно)</option>
                {SUBJECTS.map((s) => <option key={s} value={s}>{s}</option>)}
              </select>
              <select value={grade} onChange={(e) => setGrade(e.target.value)} style={input}>
                <option value="">Класс (необязательно)</option>
                {CLASSES.map((c) => <option key={c} value={c}>{c}</option>)}
              </select>
            </>
          ) : (
            <select value={docType} onChange={(e) => setDocType(e.target.value)} style={input}>
              <option value="">Тип документа (необязательно)</option>
              {DOC_TYPES.map((d) => <option key={d.value} value={d.value}>{d.label}</option>)}
            </select>
          )}
        </div>
        <button onClick={handleCreate} disabled={submitting} style={{ ...button, background: "#dc2626", color: "#fff", borderColor: "#dc2626" }}>
          {submitting ? "Загрузка..." : "Добавить"}
        </button>
      </section>

      <div style={{ marginBottom: 10 }}>
        <input
          placeholder="Поиск по названию..."
          value={q}
          onChange={(e) => setQ(e.target.value)}
          style={{ ...input, maxWidth: 320 }}
        />
      </div>

      {items === null ? (
        <p style={{ fontSize: 13, color: "#6b7280" }}>Загрузка...</p>
      ) : items.length === 0 ? (
        <p style={{ fontSize: 13, color: "#6b7280" }}>Ничего не найдено.</p>
      ) : (
        <div style={{ overflowX: "auto" }}>
          <table style={{ borderCollapse: "collapse", width: "100%", fontSize: 13 }}>
            <thead>
              <tr>
                <th style={head}>Название</th>
                <th style={head}>Категория</th>
                <th style={head}>Класс/тип</th>
                <th style={head}>Размер</th>
                <th style={head}>Опубликован</th>
                <th style={head}></th>
              </tr>
            </thead>
            <tbody>
              {items.map((item) => (
                <tr key={item.id}>
                  <td style={cell}>{item.title}</td>
                  <td style={cell}>{item.category === "book" ? "Книга" : "Другое"}</td>
                  <td style={cell}>{item.category === "book" ? (item.grade ?? "—") : (item.doc_type ?? "—")}</td>
                  <td style={cell}>{formatSize(item.size_bytes)}</td>
                  <td style={cell}>
                    <button
                      onClick={() => handleTogglePublished(item)}
                      disabled={busyId === item.id}
                      style={{ ...button, color: item.is_published ? "#16a34a" : "#6b7280" }}
                    >
                      {item.is_published ? "Да" : "Скрыт"}
                    </button>
                  </td>
                  <td style={cell}>
                    <button onClick={() => handleDelete(item)} disabled={busyId === item.id} style={{ ...button, color: "#b91c1c" }}>
                      Удалить
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}
