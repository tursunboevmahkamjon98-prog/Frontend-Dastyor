"use client";

import { Suspense, useCallback, useEffect, useState } from "react";
import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { Trash2, X } from "lucide-react";
import { adminApi, ApiError, type AdminMaterialOut, type MaterialType } from "@/lib/api";
import { AdminPage, Badge, Confirm, FIELD, ListState, MessageLine, PAGE_SIZE, Pager, Panel, SearchField, type Message } from "@/components/admin/ui";

const TYPES: Record<MaterialType, string> = {
  konspekt: "Конспект", lektsiya: "Лекция", test: "Тест", prezentatsiya: "Презентация", amaliy: "Практика", igra: "Игра",
};

function Materials() {
  const owner = useSearchParams().get("owner") ?? undefined;
  const router = useRouter();
  const [items, setItems] = useState<AdminMaterialOut[] | null>(null);
  const [total, setTotal] = useState(0);
  const [q, setQ] = useState("");
  const [type, setType] = useState<MaterialType | "">("");
  const [offset, setOffset] = useState(0);
  const [removing, setRemoving] = useState<AdminMaterialOut | null>(null);
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState<Message>(null);

  const load = useCallback(async (isCurrent: () => boolean) => {
    try {
      const page = await adminApi.listMaterials({ q: q.trim() || undefined, type: type || undefined, user_id: owner, limit: PAGE_SIZE, offset });
      if (!isCurrent()) return;
      setItems(page.items);
      setTotal(page.total);
    } catch (err) {
      if (!isCurrent()) return;
      setItems((prev) => prev ?? []);
      setMessage({ ok: false, text: err instanceof ApiError ? err.message : "Не удалось загрузить материалы" });
    }
  }, [q, type, owner, offset]);

  useEffect(() => {
    let current = true;
    const timer = setTimeout(() => load(() => current), 250);
    return () => { current = false; clearTimeout(timer); };
  }, [load]);

  async function remove(m: AdminMaterialOut) {
    setBusy(true);
    try {
      await adminApi.removeMaterial(m.type, m.id);
      setItems((prev) => prev && prev.filter((x) => x.id !== m.id));
      setTotal((n) => n - 1);
      setMessage({ ok: true, text: `Удалён: ${m.title || TYPES[m.type]}` });
    } catch (err) {
      setMessage({ ok: false, text: err instanceof ApiError ? err.message : "Не удалось удалить" });
    } finally {
      setBusy(false);
      setRemoving(null);
    }
  }

  return (
    <AdminPage title="Материалы" subtitle={items ? `Найдено ${total}` : " "}>
      <MessageLine message={message} />
      <div className="mb-3 flex flex-wrap items-center gap-2">
        <SearchField value={q} onChange={(v) => { setQ(v); setOffset(0); }} placeholder="Название или предмет" />
        <select value={type} onChange={(e) => { setType(e.target.value as MaterialType | ""); setOffset(0); }} aria-label="Вид материала" className={`${FIELD} sm:w-auto`}>
          <option value="">Все виды</option>
          {Object.entries(TYPES).map(([value, label]) => <option key={value} value={value}>{label}</option>)}
        </select>
        {owner && (
          <button type="button" onClick={() => { setOffset(0); router.replace("/admin/materials"); }}
            className="inline-flex max-w-full items-center gap-1.5 rounded-lg bg-primary-50 px-3 py-2 text-sm font-medium text-primary-dark">
            <span className="truncate">Автор: {items?.[0]?.owner_name ?? "выбранный пользователь"}</span><X className="h-4 w-4 shrink-0" />
          </button>
        )}
      </div>

      <Panel>
        {!items?.length ? <ListState loading={!items} empty="Ничего не найдено" /> : (
          <ul className="divide-y divide-border-light">
            {items.map((m) => (
              <li key={`${m.type}-${m.id}`} className="flex items-center transition hover:bg-surface-muted">
                <Link href={m.type === "prezentatsiya" ? `/dashboard/presentations/${m.id}/edit` : `/dashboard/materials/${m.type}/${m.id}`} target="_blank"
                  className="flex min-w-0 flex-1 items-center gap-3 py-2.5 pl-4 text-sm">
                  <span className="hidden w-28 shrink-0 sm:block"><Badge>{TYPES[m.type] ?? m.type}</Badge></span>
                  <span className="min-w-0 flex-1">
                    <span className="block truncate font-medium text-text-primary">{m.title || "Без названия"}</span>
                    <span className="block truncate text-xs text-text-tertiary"><span className="sm:hidden">{TYPES[m.type] ?? m.type} · </span>{m.subject} · {m.grade}</span>
                  </span>
                  <span className="hidden w-48 shrink-0 md:block">
                    <span className="block truncate text-text-secondary">{m.owner_name}</span>
                    <span className="block truncate text-xs text-text-tertiary">{m.owner_phone}</span>
                  </span>
                  <span className="hidden w-24 shrink-0 text-right text-text-secondary sm:block">{new Date(m.created_at).toLocaleDateString("ru-RU")}</span>
                </Link>
                <button type="button" onClick={() => setRemoving(m)} aria-label={`Удалить: ${m.title}`}
                  className="mx-2 grid h-9 w-9 shrink-0 place-items-center rounded-lg text-text-tertiary transition hover:bg-red-50 hover:text-red-700">
                  <Trash2 className="h-4 w-4" />
                </button>
              </li>
            ))}
          </ul>
        )}
        <Pager offset={offset} total={total} onChange={setOffset} />
      </Panel>
      {removing && (
        <Confirm title="Удалить материал?" busy={busy} action="Удалить" onClose={() => setRemoving(null)} onConfirm={() => remove(removing)}
          text={`«${removing.title}» пропадёт у автора (${removing.owner_name}). Вернуть его будет нельзя.`} />
      )}
    </AdminPage>
  );
}

export default function AdminMaterialsPage() {
  return <Suspense><Materials /></Suspense>;
}
