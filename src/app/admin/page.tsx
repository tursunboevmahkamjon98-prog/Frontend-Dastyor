"use client";

import { useCallback, useEffect, useState } from "react";
import { ChevronRight, MessageSquare, X } from "lucide-react";
import { adminApi, ApiError, type AdminDashboardStats, type AdminUserOut, type AdminUserSort } from "@/lib/api";
import { useAuth } from "@/lib/auth-context";
import { AdminPage, Badge, BUTTON, FIELD, ListState, MessageLine, PAGE_SIZE, Pager, Panel, PRIMARY, SearchField, Tabs, type Message } from "@/components/admin/ui";
import { lastSeen } from "@/components/admin/format";
import SmsDialog from "@/components/admin/SmsDialog";
import UserDrawer from "@/components/admin/UserDrawer";

type View = "all" | "active" | "admins" | "premium";
const VIEWS: { value: View; label: string }[] = [
  { value: "all", label: "Все" },
  { value: "active", label: "Активные" },
  { value: "premium", label: "Premium" },
  { value: "admins", label: "Админы" },
];
const SORTS: { value: AdminUserSort; label: string }[] = [
  { value: "created_desc", label: "Сначала новые" },
  { value: "last_seen_desc", label: "Недавно были" },
  { value: "balance_desc", label: "Больше баланс" },
  { value: "name_asc", label: "По имени" },
];

export default function AdminUsersPage() {
  const { user: me } = useAuth();
  const [stats, setStats] = useState<AdminDashboardStats | null>(null);
  const [users, setUsers] = useState<AdminUserOut[] | null>(null);
  const [total, setTotal] = useState(0);
  const [q, setQ] = useState("");
  const [view, setView] = useState<View>("all");
  const [sort, setSort] = useState<AdminUserSort>("created_desc");
  const [offset, setOffset] = useState(0);
  const [picked, setPicked] = useState<Map<string, AdminUserOut>>(new Map());
  const [openId, setOpenId] = useState<string | null>(null);
  const [smsTo, setSmsTo] = useState<AdminUserOut[] | null>(null);
  const [message, setMessage] = useState<Message>(null);

  useEffect(() => {
    adminApi.stats().then(setStats).catch(() => {});
  }, []);

  const load = useCallback(async (isCurrent: () => boolean) => {
    const filter = {
      q: q.trim() || undefined,
      active_7d_only: view === "active" || undefined,
      premium_only: view === "premium" || undefined,
      admin_only: view === "admins" || undefined,
    };
    try {
      const [rows, count] = await Promise.all([
        adminApi.listUsers({ ...filter, sort, limit: PAGE_SIZE, offset }),
        adminApi.countUsers(filter),
      ]);
      if (!isCurrent()) return;
      setUsers(rows);
      setTotal(count.total);
    } catch (err) {
      if (!isCurrent()) return;
      setUsers((prev) => prev ?? []);
      setMessage({ ok: false, text: err instanceof ApiError ? err.message : "Не удалось загрузить пользователей" });
    }
  }, [q, view, sort, offset]);

  useEffect(() => {
    let current = true;
    const timer = setTimeout(() => load(() => current), 250);
    return () => { current = false; clearTimeout(timer); };
  }, [load]);

  function toggle(u: AdminUserOut) {
    setPicked((prev) => {
      const next = new Map(prev);
      if (!next.delete(u.id)) next.set(u.id, u);
      return next;
    });
  }

  const allPicked = !!users?.length && users.every((u) => picked.has(u.id));
  function toggleAll() {
    setPicked((prev) => {
      const next = new Map(prev);
      for (const u of users ?? []) if (allPicked) next.delete(u.id); else next.set(u.id, u);
      return next;
    });
  }

  const open = users?.find((u) => u.id === openId);

  return (
    <AdminPage title="Пользователи"
      subtitle={stats ? `Всего ${stats.total_users} · активны за 7 дней ${stats.active_7d_users} · материалов ${stats.total_materials}` : " "}>
      <MessageLine message={message} />
      <div className="mb-3 flex flex-wrap items-center gap-2">
        <SearchField value={q} onChange={(v) => { setQ(v); setOffset(0); }} placeholder="Имя, телефон, email или ID" />
        <Tabs value={view} options={VIEWS} onChange={(v) => { setView(v); setOffset(0); }} />
        <select value={sort} onChange={(e) => { setSort(e.target.value as AdminUserSort); setOffset(0); }} aria-label="Сортировка" className={`${FIELD} sm:w-auto`}>
          {SORTS.map((s) => <option key={s.value} value={s.value}>{s.label}</option>)}
        </select>
      </div>

      <Panel>
        {!users?.length ? <ListState loading={!users} empty="Никого не найдено" /> : (
          <table className="w-full table-fixed text-sm">
            <thead>
              <tr className="border-b border-border-light text-left text-xs text-text-tertiary">
                <th className="w-11 py-2.5 pl-4"><input type="checkbox" checked={allPicked} onChange={toggleAll} aria-label="Выбрать всех на странице" className="block h-4 w-4 accent-primary" /></th>
                <th className="py-2.5 pr-3 font-medium">Пользователь</th>
                <th className="w-24 py-2.5 pr-3 text-right font-medium sm:w-28">Баланс</th>
                <th className="hidden w-28 py-2.5 pr-3 text-right font-medium md:table-cell">Материалы</th>
                <th className="hidden w-36 py-2.5 pl-4 pr-3 font-medium md:table-cell">Был на сайте</th>
                <th className="hidden w-28 py-2.5 pr-3 font-medium xl:table-cell">Создан</th>
                <th className="w-9 sm:w-11" />
              </tr>
            </thead>
            <tbody className="divide-y divide-border-light">
              {users.map((u) => {
                const seen = lastSeen(u.last_seen_at);
                return (
                  <tr key={u.id} onClick={() => setOpenId(u.id)} className={`cursor-pointer transition hover:bg-surface-muted ${picked.has(u.id) ? "bg-primary-50/50" : ""}`}>
                    <td className="py-2.5 pl-4" onClick={(e) => e.stopPropagation()}>
                      <input type="checkbox" checked={picked.has(u.id)} onChange={() => toggle(u)} aria-label={`Выбрать: ${u.full_name}`} className="block h-4 w-4 accent-primary" />
                    </td>
                    <td className="py-2.5 pr-3">
                      <span className="flex items-center gap-2">
                        <button type="button" className="truncate text-left font-medium text-text-primary">{u.full_name}</button>
                        {u.role === "admin" && <Badge tone="red">админ</Badge>}
                        {u.is_premium && <Badge tone="amber">premium</Badge>}
                      </span>
                      <span className="block truncate text-xs text-text-tertiary">{u.phone ?? u.email ?? "—"}</span>
                    </td>
                    <td className="py-2.5 pr-3 text-right font-medium tabular-nums">{u.balance_somoni.toFixed(2)}</td>
                    <td className="hidden py-2.5 pr-3 text-right tabular-nums text-text-secondary md:table-cell">{u.material_count}</td>
                    <td className="hidden py-2.5 pl-4 pr-3 text-text-secondary md:table-cell">
                      <span className="flex items-center gap-2"><span className={`h-1.5 w-1.5 shrink-0 rounded-full ${seen.active ? "bg-emerald-500" : "bg-border"}`} />{seen.text}</span>
                    </td>
                    <td className="hidden py-2.5 pr-3 text-text-secondary xl:table-cell">{new Date(u.created_at).toLocaleDateString("ru-RU")}</td>
                    <td className="pr-3 text-text-tertiary"><ChevronRight className="ml-auto h-4 w-4" /></td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        )}
        <Pager offset={offset} total={total} onChange={setOffset} />
      </Panel>

      {picked.size > 0 && (
        <div className="fixed inset-x-4 bottom-20 z-10 mx-auto flex max-w-md items-center gap-2 rounded-xl border border-border bg-white p-2 pl-4 shadow-lg lg:bottom-6 lg:left-60">
          <span className="flex-1 text-sm font-medium">Выбрано: {picked.size}</span>
          <button type="button" onClick={() => setSmsTo([...picked.values()])} className={PRIMARY}><MessageSquare className="h-4 w-4" /> Написать SMS</button>
          <button type="button" onClick={() => setPicked(new Map())} aria-label="Снять выбор" className={`${BUTTON} px-2`}><X className="h-4 w-4" /></button>
        </div>
      )}

      {open && (
        <UserDrawer key={open.id} user={open} isSelf={open.id === me?.id} onClose={() => setOpenId(null)} onSms={() => setSmsTo([open])}
          onChange={(u) => setUsers((prev) => prev && prev.map((x) => (x.id === u.id ? u : x)))}
          onRemoved={(u) => {
            setOpenId(null);
            setUsers((prev) => prev && prev.filter((x) => x.id !== u.id));
            setTotal((n) => n - 1);
            setPicked((prev) => { const next = new Map(prev); next.delete(u.id); return next; });
            setMessage({ ok: true, text: `Пользователь удалён: ${u.full_name}` });
          }} />
      )}
      {smsTo && <SmsDialog users={smsTo} onClose={() => setSmsTo(null)} />}
    </AdminPage>
  );
}
