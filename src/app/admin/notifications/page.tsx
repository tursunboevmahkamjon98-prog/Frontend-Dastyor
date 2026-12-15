"use client";

import { useEffect, useState } from "react";
import { Bell, Check, Loader2, Search, Users as UsersIcon, User as UserIcon } from "lucide-react";
import { adminApi, ApiError, type AdminUserOut } from "@/lib/api";
import { useT } from "@/lib/i18n";

const input =
  "rounded-xl border border-border bg-white px-3 py-2 text-sm text-text-primary shadow-[inset_0_2px_3px_rgba(0,0,0,0.04)] outline-none transition focus:border-primary focus:ring-4 focus:ring-primary/10";
const primaryBtn =
  "rounded-lg bg-gradient-to-b from-primary-light to-primary px-4 py-2 text-sm font-semibold text-white shadow-[0_2px_0_0_var(--color-primary-dark)] transition hover:-translate-y-0.5 disabled:pointer-events-none disabled:opacity-60";

function card(extra = "") {
  return `rounded-[20px] border border-border-light bg-white p-4 shadow-card sm:p-5 ${extra}`;
}

export default function AdminNotificationsPage() {
  const t = useT();
  const [target, setTarget] = useState<"all" | "one">("all");
  const [query, setQuery] = useState("");
  const [results, setResults] = useState<AdminUserOut[]>([]);
  const [picked, setPicked] = useState<AdminUserOut | null>(null);
  const [body, setBody] = useState("");
  const [sending, setSending] = useState(false);
  const [message, setMessage] = useState<{ kind: "ok" | "error"; text: string } | null>(null);

  useEffect(() => {
    if (target !== "one" || picked || !query.trim()) return;
    const handle = window.setTimeout(() => {
      adminApi
        .listUsers({ q: query.trim(), limit: 8 })
        .then(setResults)
        .catch(() => setResults([]));
    }, 300);
    return () => {
      window.clearTimeout(handle);
      setResults([]);
    };
  }, [query, target, picked]);

  async function send() {
    setMessage(null);
    if (target === "one" && !picked) {
      setMessage({ kind: "error", text: t("notif.selectUserError") });
      return;
    }
    if (!body.trim()) return;
    setSending(true);
    try {
      if (target === "all") {
        const r = await adminApi.sendNotificationToAll(body.trim());
        setMessage({ kind: "ok", text: `${t("notif.sentToAll")} (${r.sent})` });
      } else if (picked) {
        await adminApi.sendNotificationToUser(picked.id, body.trim());
        setMessage({ kind: "ok", text: `${t("notif.sentToUser")}: ${picked.full_name}` });
      }
      setBody("");
      setPicked(null);
      setQuery("");
    } catch (err) {
      setMessage({ kind: "error", text: err instanceof ApiError ? err.message : t("common.error") });
    } finally {
      setSending(false);
    }
  }

  return (
    <div className="space-y-5">
      <div className={card()}>
        <div className="mb-4 flex items-center gap-2">
          <div className="grid h-8 w-8 place-items-center rounded-lg bg-primary-50 text-primary">
            <Bell size={15} />
          </div>
          <h1 className="text-sm font-semibold text-text-primary">{t("notif.composeTitle")}</h1>
        </div>

        <div className="mb-4 flex flex-wrap gap-2">
          <button
            type="button"
            onClick={() => { setTarget("all"); setPicked(null); }}
            className={`flex items-center gap-1.5 rounded-xl border px-3.5 py-2 text-sm font-medium transition ${
              target === "all" ? "border-primary bg-primary-50 text-primary-dark" : "border-border-light bg-white text-text-secondary"
            }`}
          >
            <UsersIcon size={14} /> {t("notif.targetAll")}
          </button>
          <button
            type="button"
            onClick={() => setTarget("one")}
            className={`flex items-center gap-1.5 rounded-xl border px-3.5 py-2 text-sm font-medium transition ${
              target === "one" ? "border-primary bg-primary-50 text-primary-dark" : "border-border-light bg-white text-text-secondary"
            }`}
          >
            <UserIcon size={14} /> {t("notif.targetOne")}
          </button>
        </div>

        {target === "one" && (
          <div className="relative mb-4 max-w-md">
            {picked ? (
              <div className="flex items-center justify-between rounded-xl border border-primary/30 bg-primary-50 px-3 py-2 text-sm">
                <span className="font-medium text-text-primary">{picked.full_name} · {picked.phone ?? picked.email}</span>
                <button type="button" onClick={() => setPicked(null)} className="text-xs font-semibold text-primary-dark">
                  ×
                </button>
              </div>
            ) : (
              <>
                <div className="relative">
                  <Search size={14} className="pointer-events-none absolute left-3 top-1/2 -translate-y-1/2 text-text-tertiary" />
                  <input
                    value={query}
                    onChange={(e) => setQuery(e.target.value)}
                    placeholder={t("notif.userPlaceholder")}
                    className={`${input} w-full pl-8`}
                  />
                </div>
                {results.length > 0 && (
                  <ul className="absolute z-10 mt-1 w-full overflow-hidden rounded-xl border border-border-light bg-white shadow-[0_8px_24px_-8px_rgba(0,0,0,0.15)]">
                    {results.map((u) => (
                      <li key={u.id}>
                        <button
                          type="button"
                          onClick={() => { setPicked(u); setResults([]); }}
                          className="flex w-full items-center justify-between px-3 py-2 text-left text-sm hover:bg-surface-muted"
                        >
                          <span className="text-text-primary">{u.full_name}</span>
                          <span className="text-xs text-text-tertiary">{u.phone ?? u.email}</span>
                        </button>
                      </li>
                    ))}
                  </ul>
                )}
              </>
            )}
          </div>
        )}

        <textarea
          value={body}
          onChange={(e) => setBody(e.target.value)}
          maxLength={2000}
          rows={4}
          placeholder={t("notif.bodyPlaceholder")}
          className={`${input} w-full max-w-xl`}
        />
        <div className="mt-3 flex flex-wrap items-center gap-3">
          <span className="text-xs text-text-tertiary">{body.length}/2000</span>
          <button onClick={send} disabled={sending || !body.trim()} className={primaryBtn}>
            {sending ? (
              <span className="flex items-center gap-1.5"><Loader2 size={14} className="animate-spin" /> {t("notif.sending")}</span>
            ) : (
              t("notif.send")
            )}
          </button>
        </div>

        {message && (
          <p className={`mt-3 flex items-center gap-1.5 text-sm ${message.kind === "ok" ? "text-success" : "text-primary-dark"}`}>
            {message.kind === "ok" && <Check size={14} />}
            {message.text}
          </p>
        )}
      </div>
    </div>
  );
}
