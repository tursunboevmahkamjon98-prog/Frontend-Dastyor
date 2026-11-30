"use client";

import { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import {
  Users, FileText, Activity, Search, Trash2, Shield, Crown, Wallet,
  MessageSquare, ChevronLeft, ChevronRight, X, Megaphone,
} from "lucide-react";
import {
  adminApi,
  ApiError,
  type AdminUserOut,
  type AdminSmsResult,
  type AdminDashboardStats,
  type AdminMaterialOut,
  type MaterialType,
  type PromoBanner,
} from "@/lib/api";

const PAGE_SIZE = 200;
const MAT_PAGE_SIZE = 50;

const MAT_TYPES: MaterialType[] = [
  "konspekt", "lektsiya", "test", "prezentatsiya", "amaliy", "igra",
];

const MAT_TYPE_LABEL: Record<MaterialType, string> = {
  konspekt: "Конспект", lektsiya: "Лекция", test: "Тест",
  prezentatsiya: "Презентация", amaliy: "Практика", igra: "Игра",
};

const input =
  "rounded-xl border border-border bg-white px-3 py-2 text-sm text-text-primary shadow-[inset_0_2px_3px_rgba(0,0,0,0.04)] outline-none transition focus:border-primary focus:ring-4 focus:ring-primary/10";
const selectCls =
  "rounded-xl border border-border bg-white px-2.5 py-2 text-xs font-medium text-text-secondary outline-none focus:border-primary";
const pillBtn =
  "rounded-lg border border-border-light bg-white px-2.5 py-1.5 text-xs font-medium text-text-secondary transition hover:border-primary/30 hover:text-primary disabled:pointer-events-none disabled:opacity-50";
const primaryBtn =
  "rounded-lg bg-gradient-to-b from-primary-light to-primary px-3 py-1.5 text-xs font-semibold text-white shadow-[0_2px_0_0_var(--color-primary-dark)] transition hover:-translate-y-0.5 disabled:pointer-events-none disabled:opacity-60";

function card(extra = "") {
  return `rounded-[20px] border border-border-light bg-white p-4 shadow-card sm:p-5 ${extra}`;
}

function formatLastSeen(iso: string | null): { text: string; active: boolean } {
  if (!iso) return { text: "никогда", active: false };
  const diffMs = Date.now() - new Date(iso).getTime();
  const minutes = Math.floor(diffMs / 60000);
  const active = diffMs <= 7 * 24 * 60 * 60 * 1000;
  if (minutes < 1) return { text: "только что", active };
  if (minutes < 60) return { text: `${minutes} мин назад`, active };
  const hours = Math.floor(minutes / 60);
  if (hours < 24) return { text: `${hours} ч назад`, active };
  const days = Math.floor(hours / 24);
  return { text: `${days} дн назад`, active };
}

function StatCard({ icon: Icon, label, value, tone = "primary" }: {
  icon: React.ComponentType<{ size?: number; className?: string }>;
  label: string;
  value: React.ReactNode;
  tone?: "primary" | "success";
}) {
  return (
    <div className={card("flex items-center gap-3")}>
      <div
        className={`grid h-10 w-10 shrink-0 place-items-center rounded-xl ${
          tone === "success" ? "bg-emerald-50 text-emerald-600" : "bg-primary-50 text-primary"
        }`}
      >
        <Icon size={18} />
      </div>
      <div className="min-w-0">
        <p className="truncate text-lg font-bold text-text-primary">{value}</p>
        <p className="truncate text-xs text-text-secondary">{label}</p>
      </div>
    </div>
  );
}

export default function AdminConsolePage() {
  const [stats, setStats] = useState<AdminDashboardStats | null>(null);
  const [users, setUsers] = useState<AdminUserOut[]>([]);
  const [q, setQ] = useState("");
  const [activeOnly, setActiveOnly] = useState(false);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [note, setNote] = useState<string | null>(null);
  const [selected, setSelected] = useState<Set<string>>(new Set());
  const [smsText, setSmsText] = useState("");
  const [sending, setSending] = useState(false);
  const [smsResults, setSmsResults] = useState<AdminSmsResult[] | null>(null);
  const [confirmDelete, setConfirmDelete] = useState<string | null>(null);
  const [topUp, setTopUp] = useState<Record<string, string>>({});
  const [materials, setMaterials] = useState<AdminMaterialOut[]>([]);
  const [matTotal, setMatTotal] = useState(0);
  const [matLoading, setMatLoading] = useState(false);
  const [matQ, setMatQ] = useState("");
  const [matType, setMatType] = useState<MaterialType | "">("");
  const [matOwner, setMatOwner] = useState<{ id: string; name: string } | null>(null);
  const [matOffset, setMatOffset] = useState(0);
  const [banner, setBanner] = useState<PromoBanner>({ enabled: false, title: "", subtitle: "", button_text: "" });
  const [bannerSaving, setBannerSaving] = useState(false);

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const rows = await adminApi.listUsers({
        q: q || undefined,
        active_7d_only: activeOnly || undefined,
        sort: activeOnly ? "last_seen_desc" : undefined,
        limit: PAGE_SIZE,
      });
      setUsers(rows);
      setSelected((prev) => {
        const alive = new Set(rows.map((r) => r.id));
        return new Set([...prev].filter((id) => alive.has(id)));
      });
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Не удалось загрузить пользователей");
    } finally {
      setLoading(false);
    }
  }, [q, activeOnly]);

  useEffect(() => {
    const t = setTimeout(load, 250);
    return () => clearTimeout(t);
  }, [load]);

  useEffect(() => {
    const t = setTimeout(() => {
      adminApi.stats().then(setStats).catch(() => setStats(null));
    }, 0);
    return () => clearTimeout(t);
  }, []);

  useEffect(() => {
    adminApi.promoBanner().then(setBanner).catch(() => {});
  }, []);

  async function saveBanner() {
    setBannerSaving(true);
    setError(null);
    setNote(null);
    try {
      const saved = await adminApi.updatePromoBanner(banner);
      setBanner(saved);
      setNote("баннер сохранён");
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Ошибка");
    } finally {
      setBannerSaving(false);
    }
  }

  function replace(user: AdminUserOut) {
    setUsers((prev) => prev.map((u) => (u.id === user.id ? user : u)));
  }

  async function act(fn: () => Promise<void>, label: string) {
    setError(null);
    setNote(null);
    try {
      await fn();
      setNote(label);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Ошибка");
    }
  }

  function toggle(id: string) {
    setSelected((prev) => {
      const next = new Set(prev);
      if (next.has(id)) next.delete(id);
      else next.add(id);
      return next;
    });
  }

  function toggleAll() {
    setSelected((prev) => (prev.size === users.length ? new Set() : new Set(users.map((u) => u.id))));
  }

  const loadMaterials = useCallback(async () => {
    setMatLoading(true);
    try {
      const page = await adminApi.listMaterials({
        q: matQ || undefined,
        type: matType || undefined,
        user_id: matOwner?.id,
        limit: MAT_PAGE_SIZE,
        offset: matOffset,
      });
      setMaterials(page.items);
      setMatTotal(page.total);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Не удалось загрузить материалы");
    } finally {
      setMatLoading(false);
    }
  }, [matQ, matType, matOwner, matOffset]);

  useEffect(() => {
    const t = setTimeout(loadMaterials, 250);
    return () => clearTimeout(t);
  }, [loadMaterials]);

  function filterByOwner(user: AdminUserOut) {
    setMatOwner({ id: user.id, name: user.full_name });
    setMatOffset(0);
    document.getElementById("materials")?.scrollIntoView({ behavior: "smooth" });
  }

  const withPhone = users.filter((u) => selected.has(u.id) && u.phone).length;
  const noPhone = selected.size - withPhone;

  async function sendBulk() {
    if (!smsText.trim() || selected.size === 0) return;
    setSending(true);
    setError(null);
    setNote(null);
    setSmsResults(null);
    try {
      const report = await adminApi.sendBulkSms([...selected], smsText);
      setSmsResults(report.results);
      setNote(`Отправлено: ${report.sent}, не отправлено: ${report.failed}`);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Не удалось отправить");
    } finally {
      setSending(false);
    }
  }

  async function sendOne(user: AdminUserOut) {
    if (!smsText.trim()) {
      setError("Сначала напишите текст SMS ниже");
      return;
    }
    setSending(true);
    setError(null);
    setNote(null);
    setSmsResults(null);
    try {
      const r = await adminApi.sendSms(user.id, smsText);
      setSmsResults([r]);
      setNote(r.sent ? `Отправлено: ${user.full_name}` : `Не отправлено: ${r.error ?? "?"}`);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Не удалось отправить");
    } finally {
      setSending(false);
    }
  }

  return (
    <div className="space-y-5 pb-16">
      {(error || note) && (
        <div
          className={`rounded-xl px-4 py-2.5 text-sm font-medium ${
            error ? "bg-red-50 text-red-700" : "bg-emerald-50 text-emerald-700"
          }`}
        >
          {error ?? note}
        </div>
      )}

      {/* Stats */}
      <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
        <StatCard icon={Users} label="всего пользователей" value={stats?.total_users ?? "—"} />
        <StatCard icon={Activity} label="активны за 7 дней" value={stats?.active_7d_users ?? "—"} tone="success" />
        <StatCard icon={FileText} label="всего материалов" value={stats?.total_materials ?? "—"} />
        <div className={card("flex flex-col justify-center gap-1 text-xs text-text-secondary")}>
          <p>конспекты: <span className="font-semibold text-text-primary">{stats?.total_konspekts ?? "—"}</span></p>
          <p>тесты: <span className="font-semibold text-text-primary">{stats?.total_tests ?? "—"}</span></p>
          <p>презентации: <span className="font-semibold text-text-primary">{stats?.total_presentations ?? "—"}</span></p>
        </div>
      </div>

      {/* Promo banner */}
      <div className={card()}>
        <div className="mb-3 flex items-center gap-2">
          <div className="grid h-8 w-8 place-items-center rounded-lg bg-primary-50 text-primary">
            <Megaphone size={15} />
          </div>
          <h2 className="text-sm font-semibold text-text-primary">Бонус-баннер на главной</h2>
        </div>
        <label className="mb-3 flex items-center gap-2 text-sm text-text-secondary">
          <input
            type="checkbox"
            checked={banner.enabled}
            onChange={(e) => setBanner((b) => ({ ...b, enabled: e.target.checked }))}
            className="h-4 w-4 accent-primary"
          />
          показывать на дашборде
        </label>
        <div className="grid gap-2.5 sm:grid-cols-3">
          <input
            value={banner.title}
            onChange={(e) => setBanner((b) => ({ ...b, title: e.target.value }))}
            placeholder="заголовок"
            className={input}
          />
          <input
            value={banner.subtitle}
            onChange={(e) => setBanner((b) => ({ ...b, subtitle: e.target.value }))}
            placeholder="подзаголовок"
            className={input}
          />
          <input
            value={banner.button_text}
            onChange={(e) => setBanner((b) => ({ ...b, button_text: e.target.value }))}
            placeholder="текст кнопки (пусто = без кнопки)"
            className={input}
          />
        </div>
        <button onClick={saveBanner} disabled={bannerSaving} className={`${primaryBtn} mt-3`}>
          {bannerSaving ? "..." : "сохранить"}
        </button>
      </div>

      {/* Users */}
      <div className={card()}>
        <div className="mb-3 flex flex-wrap items-center gap-2">
          <div className="relative flex-1 min-w-[220px]">
            <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-text-tertiary" />
            <input
              value={q}
              onChange={(e) => setQ(e.target.value)}
              placeholder="поиск: имя, телефон, email"
              className={`${input} w-full pl-9`}
            />
          </div>
          <label className="flex shrink-0 items-center gap-1.5 rounded-xl border border-border-light px-2.5 py-2 text-xs font-medium text-text-secondary">
            <input
              type="checkbox"
              checked={activeOnly}
              onChange={(e) => setActiveOnly(e.target.checked)}
              className="h-3.5 w-3.5 accent-primary"
            />
            только активные (7д)
          </label>
          <button onClick={load} disabled={loading} className={pillBtn}>
            {loading ? "..." : "обновить"}
          </button>
          <span className="text-xs text-text-tertiary">
            показано {users.length} (лимит {PAGE_SIZE}), выбрано {selected.size}
          </span>
        </div>

        <div className="-mx-4 overflow-x-auto px-4 sm:-mx-5 sm:px-5">
          <table className="w-full min-w-[920px] border-collapse text-sm">
            <thead>
              <tr className="border-b border-border-light text-left text-xs text-text-tertiary">
                <th className="py-2 pr-2">
                  <input type="checkbox" checked={users.length > 0 && selected.size === users.length} onChange={toggleAll} className="h-3.5 w-3.5 accent-primary" />
                </th>
                <th className="py-2 pr-3 font-medium">пользователь</th>
                <th className="py-2 pr-3 font-medium">роль</th>
                <th className="py-2 pr-3 font-medium">баланс</th>
                <th className="py-2 pr-3 font-medium">к/т/п</th>
                <th className="py-2 pr-3 font-medium">активность</th>
                <th className="py-2 pr-3 font-medium">создан</th>
                <th className="py-2 font-medium">действия</th>
              </tr>
            </thead>
            <tbody>
              {users.map((u) => {
                const seen = formatLastSeen(u.last_seen_at);
                return (
                  <tr key={u.id} className="border-b border-border-light/70 align-top last:border-0 hover:bg-surface-muted/60">
                    <td className="py-2.5 pr-2">
                      <input type="checkbox" checked={selected.has(u.id)} onChange={() => toggle(u.id)} className="h-3.5 w-3.5 accent-primary" />
                    </td>
                    <td className="py-2.5 pr-3">
                      <p className="font-medium text-text-primary">{u.full_name}</p>
                      <p className="text-xs text-text-tertiary">{u.phone ?? u.email ?? "—"}</p>
                    </td>
                    <td className="py-2.5 pr-3">
                      <div className="flex flex-col gap-1">
                        <span className={`inline-flex w-fit items-center gap-1 rounded-full px-2 py-0.5 text-[11px] font-medium ${
                          u.role === "admin" ? "bg-primary-50 text-primary" : "bg-surface-muted text-text-secondary"
                        }`}>
                          {u.role === "admin" && <Shield size={10} />}
                          {u.role === "admin" ? "админ" : "user"}
                        </span>
                        {u.is_premium && (
                          <span className="inline-flex w-fit items-center gap-1 rounded-full bg-amber-50 px-2 py-0.5 text-[11px] font-medium text-amber-700">
                            <Crown size={10} /> premium
                          </span>
                        )}
                      </div>
                    </td>
                    <td className="py-2.5 pr-3 font-medium text-text-primary">{u.balance_somoni.toFixed(2)}</td>
                    <td className="py-2.5 pr-3 text-xs text-text-secondary">{u.konspekt_count}/{u.test_count}/{u.presentation_count}</td>
                    <td className="py-2.5 pr-3">
                      <span className="flex items-center gap-1.5 text-xs text-text-secondary">
                        <span className={`h-1.5 w-1.5 shrink-0 rounded-full ${seen.active ? "bg-emerald-500" : "bg-text-tertiary/40"}`} />
                        {seen.text}
                      </span>
                    </td>
                    <td className="py-2.5 pr-3 text-xs text-text-tertiary">{new Date(u.created_at).toLocaleDateString("ru-RU")}</td>
                    <td className="py-2.5">
                      <div className="flex flex-wrap items-center gap-1.5">
                        <button onClick={() => filterByOwner(u)} className={pillBtn}>материалы</button>
                        <button
                          onClick={() =>
                            act(async () => replace(await adminApi.setRole(u.id, u.role === "admin" ? "user" : "admin")),
                              `${u.full_name}: роль изменена`)
                          }
                          className={pillBtn}
                        >
                          {u.role === "admin" ? "снять админа" : "сделать админом"}
                        </button>
                        <button
                          onClick={() =>
                            act(async () => replace(await adminApi.setPremium(u.id, !u.is_premium)),
                              `${u.full_name}: premium ${u.is_premium ? "снят" : "выдан"}`)
                          }
                          className={pillBtn}
                        >
                          {u.is_premium ? "снять premium" : "выдать premium"}
                        </button>
                        <div className="flex items-center gap-1">
                          <input
                            value={topUp[u.id] ?? ""}
                            onChange={(e) => setTopUp((p) => ({ ...p, [u.id]: e.target.value }))}
                            placeholder="сомони"
                            className="w-16 rounded-lg border border-border bg-white px-1.5 py-1 text-xs outline-none focus:border-primary"
                          />
                          <button
                            onClick={() => {
                              const amount = Number(topUp[u.id]);
                              if (!Number.isFinite(amount) || amount <= 0) {
                                setError("Введите сумму больше нуля");
                                return;
                              }
                              act(async () => {
                                replace(await adminApi.addBalance(u.id, amount, "админ-консоль"));
                                setTopUp((p) => ({ ...p, [u.id]: "" }));
                              }, `${u.full_name}: +${amount} сомони`);
                            }}
                            className={pillBtn}
                            title="пополнить баланс"
                          >
                            <Wallet size={12} />
                          </button>
                        </div>
                        <button onClick={() => sendOne(u)} disabled={sending || !u.phone} className={pillBtn} title="отправить SMS">
                          <MessageSquare size={12} />
                        </button>
                        {confirmDelete === u.id ? (
                          <>
                            <button
                              onClick={() =>
                                act(async () => {
                                  await adminApi.removeUser(u.id);
                                  setUsers((prev) => prev.filter((x) => x.id !== u.id));
                                  setConfirmDelete(null);
                                }, `${u.full_name}: удалён`)
                              }
                              className="rounded-lg bg-red-600 px-2.5 py-1.5 text-xs font-semibold text-white"
                            >
                              точно?
                            </button>
                            <button onClick={() => setConfirmDelete(null)} className={pillBtn}>
                              <X size={12} />
                            </button>
                          </>
                        ) : (
                          <button onClick={() => setConfirmDelete(u.id)} className={`${pillBtn} text-red-600 hover:border-red-200`} title="удалить">
                            <Trash2 size={12} />
                          </button>
                        )}
                      </div>
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      </div>

      {/* Materials */}
      <div id="materials" className={card()}>
        <h2 className="mb-3 text-sm font-semibold text-text-primary">Материалы</h2>
        <div className="mb-3 flex flex-wrap items-center gap-2">
          <div className="relative min-w-[200px]">
            <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-text-tertiary" />
            <input
              value={matQ}
              onChange={(e) => { setMatQ(e.target.value); setMatOffset(0); }}
              placeholder="поиск: название, предмет"
              className={`${input} pl-9`}
            />
          </div>
          <select
            value={matType}
            onChange={(e) => { setMatType(e.target.value as MaterialType | ""); setMatOffset(0); }}
            className={selectCls}
          >
            <option value="">все типы</option>
            {MAT_TYPES.map((t) => (
              <option key={t} value={t}>{MAT_TYPE_LABEL[t]}</option>
            ))}
          </select>
          {matOwner && (
            <span className="flex items-center gap-1.5 rounded-full bg-primary-50 px-2.5 py-1 text-xs font-medium text-primary">
              {matOwner.name}
              <button onClick={() => { setMatOwner(null); setMatOffset(0); }}>
                <X size={11} />
              </button>
            </span>
          )}
          <button onClick={loadMaterials} disabled={matLoading} className={pillBtn}>
            {matLoading ? "..." : "обновить"}
          </button>
          <span className="text-xs text-text-tertiary">
            {matTotal === 0 ? "ничего не найдено" : `${matOffset + 1}–${Math.min(matOffset + MAT_PAGE_SIZE, matTotal)} из ${matTotal}`}
          </span>
          <div className="ml-auto flex items-center gap-1">
            <button onClick={() => setMatOffset(Math.max(matOffset - MAT_PAGE_SIZE, 0))} disabled={matOffset === 0} className={pillBtn}>
              <ChevronLeft size={13} />
            </button>
            <button onClick={() => setMatOffset(matOffset + MAT_PAGE_SIZE)} disabled={matOffset + MAT_PAGE_SIZE >= matTotal} className={pillBtn}>
              <ChevronRight size={13} />
            </button>
          </div>
        </div>

        <div className="-mx-4 overflow-x-auto px-4 sm:-mx-5 sm:px-5">
          <table className="w-full min-w-[760px] border-collapse text-sm">
            <thead>
              <tr className="border-b border-border-light text-left text-xs text-text-tertiary">
                <th className="py-2 pr-3 font-medium">тип</th>
                <th className="py-2 pr-3 font-medium">название</th>
                <th className="py-2 pr-3 font-medium">предмет / класс</th>
                <th className="py-2 pr-3 font-medium">автор</th>
                <th className="py-2 pr-3 font-medium">создан</th>
                <th className="py-2 font-medium">действия</th>
              </tr>
            </thead>
            <tbody>
              {materials.map((m) => (
                <tr key={`${m.type}-${m.id}`} className="border-b border-border-light/70 last:border-0 hover:bg-surface-muted/60">
                  <td className="py-2.5 pr-3">
                    <span className="rounded-full bg-surface-muted px-2 py-0.5 text-[11px] font-medium text-text-secondary">
                      {MAT_TYPE_LABEL[m.type as MaterialType] ?? m.type}
                    </span>
                  </td>
                  <td className="max-w-[260px] truncate py-2.5 pr-3 text-text-primary">{m.title || "—"}</td>
                  <td className="py-2.5 pr-3 text-xs text-text-secondary">{m.subject} · {m.grade}</td>
                  <td className="py-2.5 pr-3 text-xs text-text-secondary">
                    {m.owner_name}{m.owner_phone ? ` (${m.owner_phone})` : ""}
                  </td>
                  <td className="py-2.5 pr-3 text-xs text-text-tertiary">{new Date(m.created_at).toLocaleDateString("ru-RU")}</td>
                  <td className="py-2.5">
                    <div className="flex items-center gap-1.5">
                      <Link
                        href={`/dashboard/materials/${m.type}/${m.id}`}
                        target="_blank"
                        className={pillBtn}
                      >
                        открыть
                      </Link>
                      <button
                        onClick={() =>
                          act(async () => {
                            await adminApi.removeMaterial(m.type, m.id);
                            setMaterials((prev) => prev.filter((x) => x.id !== m.id));
                            setMatTotal((n) => Math.max(n - 1, 0));
                          }, `${m.title || m.id}: удалён`)
                        }
                        className={`${pillBtn} text-red-600 hover:border-red-200`}
                      >
                        <Trash2 size={12} />
                      </button>
                    </div>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>

      {/* SMS */}
      <div className={card()}>
        <div className="mb-3 flex items-center gap-2">
          <div className="grid h-8 w-8 place-items-center rounded-lg bg-primary-50 text-primary">
            <MessageSquare size={15} />
          </div>
          <h2 className="text-sm font-semibold text-text-primary">SMS-рассылка</h2>
        </div>
        <textarea
          value={smsText}
          onChange={(e) => setSmsText(e.target.value)}
          maxLength={480}
          rows={3}
          placeholder="Текст сообщения"
          className={`${input} w-full max-w-xl`}
        />
        <div className="mt-2.5 flex flex-wrap items-center gap-3">
          <span className="text-xs text-text-tertiary">{smsText.length}/480 символов</span>
          <button onClick={sendBulk} disabled={sending || selected.size === 0 || !smsText.trim()} className={primaryBtn}>
            {sending ? "отправка..." : `отправить выбранным (${withPhone})`}
          </button>
          {noPhone > 0 && <span className="text-xs text-red-600">без номера: {noPhone}</span>}
        </div>
        <p className="mt-2 text-xs text-text-tertiary">
          Кнопка <MessageSquare size={11} className="inline" /> в строке пользователя отправляет тот же текст одному адресату.
        </p>

        {smsResults?.some((r) => r.dry_run) && (
          <p className="mt-2 text-xs font-medium text-red-600">
            SMS_DRY_RUN включён на сервере — ни одно сообщение реально не ушло.
          </p>
        )}

        {smsResults && (
          <div className="mt-3 overflow-x-auto">
            <table className="w-full min-w-[360px] border-collapse text-sm">
              <thead>
                <tr className="border-b border-border-light text-left text-xs text-text-tertiary">
                  <th className="py-2 pr-3 font-medium">кому</th>
                  <th className="py-2 pr-3 font-medium">номер</th>
                  <th className="py-2 font-medium">итог</th>
                </tr>
              </thead>
              <tbody>
                {smsResults.map((r) => (
                  <tr key={r.user_id} className="border-b border-border-light/70 last:border-0">
                    <td className="py-2 pr-3">{r.full_name}</td>
                    <td className="py-2 pr-3 text-text-secondary">{r.phone ?? "—"}</td>
                    <td className={`py-2 font-medium ${r.sent ? "text-emerald-600" : "text-red-600"}`}>
                      {r.sent ? "отправлено" : r.error ?? "ошибка"}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </div>
  );
}
