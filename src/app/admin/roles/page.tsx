"use client";

import { useCallback, useEffect, useState } from "react";
import { ApiError } from "@/lib/api";
import { useAuth } from "@/lib/auth-context";
import { adminRolesApi, type AdminRosterEntry, type AdminRosterOut, type AdminTier } from "@/lib/admin-roles-api";
import { AdminPage, BUTTON, Confirm, DANGER, FIELD, ListState, MessageLine, Panel, PRIMARY, type Message } from "@/components/admin/ui";

const TIERS: { value: AdminTier; label: string }[] = [
  { value: "super", label: "Супер-администратор" },
  { value: "finance", label: "Финансы" },
  { value: "support", label: "Поддержка" },
  { value: "readonly", label: "Только просмотр" },
];

function TierSelect({ value, onChange, disabled }: { value: AdminTier; onChange: (tier: AdminTier) => void; disabled: boolean }) {
  return (
    <select value={value} onChange={(e) => onChange(e.target.value as AdminTier)} disabled={disabled} aria-label="Роль" className={`${FIELD} sm:w-52`}>
      {TIERS.map((t) => <option key={t.value} value={t.value}>{t.label}</option>)}
    </select>
  );
}

export default function AdminRolesPage() {
  const { user: me } = useAuth();
  const [roster, setRoster] = useState<AdminRosterOut | null>(null);
  const [tiers, setTiers] = useState<Record<string, AdminTier>>({});
  const [demoting, setDemoting] = useState<AdminRosterEntry | null>(null);
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState<Message>(null);

  const load = useCallback(
    () => adminRolesApi.roster().then(setRoster).catch((e) => setMessage({ ok: false, text: e instanceof ApiError ? e.message : "Не удалось загрузить список" })),
    [],
  );
  useEffect(() => { load(); }, [load]);

  async function act(run: () => Promise<unknown>, done: string) {
    setBusy(true);
    setMessage(null);
    try {
      await run();
      await load();
      setMessage({ ok: true, text: done });
    } catch (e) {
      setMessage({ ok: false, text: e instanceof ApiError ? e.message : "Не получилось. Попробуйте ещё раз." });
    } finally {
      setBusy(false);
      setDemoting(null);
    }
  }

  return (
    <AdminPage title="Администраторы" subtitle="Права действуют и на сайте, и в Telegram-боте. Нового администратора назначают в разделе «Пользователи».">
      <MessageLine message={message} />
      {!!roster?.unreviewed.length && (
        <Panel title={`Ждут проверки: ${roster.unreviewed.length}`} className="mb-4">
          <ul className="divide-y divide-border-light">
            {roster.unreviewed.map((r) => {
              const id = r.user_id;
              return (
                <li key={r.grant_id} className="flex flex-wrap items-center gap-3 px-4 py-3 text-sm">
                  <span className="min-w-0 flex-1 basis-52">
                    <span className="block truncate font-medium">{r.full_name ?? "Без имени"}</span>
                    <span className="block text-xs text-text-tertiary">Назначен в боте {new Date(r.added_at).toLocaleDateString("ru-RU")} · Telegram {r.telegram_user_id ?? "не привязан"}</span>
                  </span>
                  {id ? (
                    <>
                      <TierSelect value={tiers[id] ?? "support"} disabled={busy} onChange={(tier) => setTiers((prev) => ({ ...prev, [id]: tier }))} />
                      <button type="button" disabled={busy} className={PRIMARY} onClick={() => act(() => adminRolesApi.promote(id, tiers[id] ?? "support"), "Права подтверждены")}>Подтвердить</button>
                      <button type="button" disabled={busy} className={BUTTON} onClick={() => act(() => adminRolesApi.ignore(id), "Заявка отклонена")}>Отклонить</button>
                    </>
                  ) : <span className="text-text-tertiary">Аккаунт удалён</span>}
                </li>
              );
            })}
          </ul>
        </Panel>
      )}
      <Panel>
        {!roster ? <ListState loading={!message} empty="Список не загрузился" /> : (
          <ul className="divide-y divide-border-light">
            {roster.admins.map((a) => (
              <li key={a.user_id} className="flex flex-wrap items-center gap-3 px-4 py-3 text-sm">
                <span className="min-w-0 flex-1 basis-52">
                  <span className="block truncate font-medium">{a.full_name}{a.user_id === me?.id && " (вы)"}</span>
                  <span className="block text-xs text-text-tertiary">ID {a.short_id ?? "—"}</span>
                </span>
                <TierSelect value={a.admin_tier ?? "super"} disabled={busy} onChange={(tier) => act(() => adminRolesApi.promote(a.user_id, tier), "Роль изменена")} />
                {a.user_id !== me?.id && <button type="button" disabled={busy} className={DANGER} onClick={() => setDemoting(a)}>Снять права</button>}
              </li>
            ))}
          </ul>
        )}
      </Panel>
      {demoting && (
        <Confirm title="Снять права администратора?" busy={busy} action="Снять права" onClose={() => setDemoting(null)}
          text={`${demoting.full_name} потеряет доступ к админ-панели и к проверке платежей в боте.`}
          onConfirm={() => act(() => adminRolesApi.demote(demoting.user_id), "Права сняты")} />
      )}
    </AdminPage>
  );
}
