"use client";

import { useEffect, useState } from "react";
import { X } from "lucide-react";
import { adminApi, ApiError, type AdminUserOut, type PromoBanner } from "@/lib/api";
import { AdminPage, Confirm, FIELD, MessageLine, Panel, PRIMARY, SearchField, Tabs, type Message } from "@/components/admin/ui";

const MAX_LENGTH = 2000;
const errorText = (err: unknown) => (err instanceof ApiError ? err.message : "Не получилось. Попробуйте ещё раз.");

function Compose() {
  const [target, setTarget] = useState<"all" | "one">("all");
  const [query, setQuery] = useState("");
  const [results, setResults] = useState<AdminUserOut[]>([]);
  const [picked, setPicked] = useState<AdminUserOut | null>(null);
  const [body, setBody] = useState("");
  const [asking, setAsking] = useState(false);
  const [sending, setSending] = useState(false);
  const [message, setMessage] = useState<Message>(null);

  useEffect(() => {
    if (target !== "one" || picked || !query.trim()) return;
    let current = true;
    const timer = setTimeout(() => {
      adminApi.listUsers({ q: query.trim(), limit: 6 }).then((rows) => current && setResults(rows), () => current && setResults([]));
    }, 300);
    return () => { current = false; clearTimeout(timer); };
  }, [query, target, picked]);

  async function send() {
    setSending(true);
    setMessage(null);
    try {
      if (target === "all") {
        const { sent } = await adminApi.sendNotificationToAll(body.trim());
        setMessage({ ok: true, text: `Отправлено всем пользователям: ${sent}` });
      } else if (picked) {
        await adminApi.sendNotificationToUser(picked.id, body.trim());
        setMessage({ ok: true, text: `Отправлено: ${picked.full_name}` });
      }
      setBody("");
      setPicked(null);
      setQuery("");
    } catch (err) {
      setMessage({ ok: false, text: errorText(err) });
    } finally {
      setSending(false);
      setAsking(false);
    }
  }

  return (
    <Panel title="Сообщение в колокольчик на сайте">
      <div className="p-4">
        <MessageLine message={message} />
        <div className="mb-3 flex">
          <Tabs value={target} options={[{ value: "all", label: "Всем" }, { value: "one", label: "Одному" }]} onChange={setTarget} />
        </div>
        {target === "one" && (picked ? (
          <p className="mb-3 flex items-center justify-between gap-2 rounded-lg bg-surface-muted py-1 pl-3 pr-1 text-sm">
            <span className="min-w-0 truncate"><b className="font-medium">{picked.full_name}</b> · {picked.phone ?? picked.email}</span>
            <button type="button" onClick={() => setPicked(null)} aria-label="Выбрать другого" className="grid h-8 w-8 shrink-0 place-items-center rounded-md hover:bg-white"><X className="h-4 w-4" /></button>
          </p>
        ) : (
          <div className="mb-3">
            <SearchField value={query} onChange={setQuery} placeholder="Кому: имя, телефон или email" />
            {query.trim() && results.length > 0 && (
              <ul className="mt-1.5 divide-y divide-border-light overflow-hidden rounded-lg border border-border-light">
                {results.map((u) => (
                  <li key={u.id}>
                    <button type="button" onClick={() => setPicked(u)} className="flex w-full items-center justify-between gap-3 px-3 py-2 text-left text-sm transition hover:bg-surface-muted">
                      <span className="truncate">{u.full_name}</span><span className="shrink-0 text-xs text-text-tertiary">{u.phone ?? u.email}</span>
                    </button>
                  </li>
                ))}
              </ul>
            )}
          </div>
        ))}
        <textarea value={body} onChange={(e) => setBody(e.target.value)} maxLength={MAX_LENGTH} rows={5} placeholder="Текст сообщения" aria-label="Текст сообщения" className={FIELD} />
        <div className="mt-2 flex items-center justify-between gap-3">
          <span className="text-xs text-text-tertiary">{body.length}/{MAX_LENGTH}</span>
          <button type="button" onClick={() => (target === "all" ? setAsking(true) : send())} disabled={sending || !body.trim() || (target === "one" && !picked)} className={PRIMARY}>
            {sending ? "Отправка…" : "Отправить"}
          </button>
        </div>
      </div>
      {asking && (
        <Confirm title="Отправить всем?" busy={sending} action="Отправить всем" onClose={() => setAsking(false)} onConfirm={send}
          text="Сообщение сразу получат все пользователи. Отозвать его будет нельзя." />
      )}
    </Panel>
  );
}

function Banner() {
  const [banner, setBanner] = useState<PromoBanner | null>(null);
  const [saving, setSaving] = useState(false);
  const [message, setMessage] = useState<Message>(null);

  useEffect(() => {
    adminApi.promoBanner().then(setBanner).catch((err) => setMessage({ ok: false, text: errorText(err) }));
  }, []);

  async function save() {
    if (!banner) return;
    setSaving(true);
    try {
      setBanner(await adminApi.updatePromoBanner(banner));
      setMessage({ ok: true, text: banner.enabled ? "Сохранено, баннер виден" : "Сохранено, баннер скрыт" });
    } catch (err) {
      setMessage({ ok: false, text: errorText(err) });
    } finally {
      setSaving(false);
    }
  }

  const fields: [keyof Omit<PromoBanner, "enabled">, string][] = [["title", "Заголовок"], ["subtitle", "Подзаголовок"], ["button_text", "Текст кнопки (можно оставить пустым)"]];
  return (
    <Panel title="Баннер на главной кабинета">
      <div className="space-y-3 p-4">
        <MessageLine message={message} />
        {fields.map(([key, label]) => (
          <label key={key} className="block text-sm font-medium text-text-secondary">
            <span className="mb-1 block">{label}</span>
            <input value={banner?.[key] ?? ""} disabled={!banner} onChange={(e) => setBanner((b) => b && { ...b, [key]: e.target.value })} className={FIELD} />
          </label>
        ))}
        <div className="flex items-center justify-between gap-3 pt-1">
          <label className="flex items-center gap-2 text-sm text-text-primary">
            <input type="checkbox" checked={banner?.enabled ?? false} disabled={!banner} onChange={(e) => setBanner((b) => b && { ...b, enabled: e.target.checked })} className="h-4 w-4 accent-primary" />
            Показывать
          </label>
          <button type="button" onClick={save} disabled={saving || !banner} className={PRIMARY}>{saving ? "Сохранение…" : "Сохранить"}</button>
        </div>
      </div>
    </Panel>
  );
}

export default function AdminMessagesPage() {
  return (
    <AdminPage title="Рассылка" subtitle="SMS отправляют из раздела «Пользователи»: отметьте людей галочкой.">
      <div className="grid items-start gap-4 lg:grid-cols-2"><Compose /><Banner /></div>
    </AdminPage>
  );
}
