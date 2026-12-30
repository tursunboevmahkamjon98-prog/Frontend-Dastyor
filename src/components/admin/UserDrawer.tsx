"use client";

import { useState } from "react";
import Link from "next/link";
import { FileText, MessageSquare, Trash2 } from "lucide-react";
import { adminApi, ApiError, type AdminUserOut } from "@/lib/api";
import { Badge, BUTTON, Confirm, DANGER, Dialog, FIELD, MessageLine, PRIMARY, type Message } from "./ui";
import { lastSeen } from "./format";

export default function UserDrawer({ user, isSelf, onChange, onRemoved, onSms, onClose }: {
  user: AdminUserOut;
  isSelf: boolean;
  onChange: (user: AdminUserOut) => void;
  onRemoved: (user: AdminUserOut) => void;
  onSms: () => void;
  onClose: () => void;
}) {
  const [amount, setAmount] = useState("");
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState<Message>(null);
  const [asking, setAsking] = useState<"role" | "remove" | null>(null);
  const isAdmin = user.role === "admin";
  const sum = Number(amount.replace(",", "."));

  async function act(run: () => Promise<void>, done: string) {
    setBusy(true);
    setMessage(null);
    try {
      await run();
      setMessage({ ok: true, text: done });
    } catch (err) {
      setMessage({ ok: false, text: err instanceof ApiError ? err.message : "Не получилось. Попробуйте ещё раз." });
    } finally {
      setBusy(false);
      setAsking(null);
    }
  }

  const facts: [string, string][] = [
    ["Телефон", user.phone ?? "—"],
    ["Email", user.email ?? "—"],
    ["ID", user.short_id ?? "—"],
    ["Язык", user.language],
    ["Регистрация", new Date(user.created_at).toLocaleDateString("ru-RU")],
    ["Был на сайте", lastSeen(user.last_seen_at).text],
    ["Материалов", String(user.material_count)],
  ];

  return (
    <Dialog side title={user.full_name} onClose={onClose}>
      <MessageLine message={message} />
      {(isAdmin || user.is_premium) && (
        <p className="mb-4 flex gap-1.5">
          {isAdmin && <Badge tone="red">Администратор</Badge>}
          {user.is_premium && <Badge tone="amber">Premium</Badge>}
        </p>
      )}
      <dl className="divide-y divide-border-light text-sm">
        {facts.map(([name, value]) => (
          <div key={name} className="flex justify-between gap-4 py-2">
            <dt className="text-text-tertiary">{name}</dt>
            <dd className="min-w-0 break-words text-right font-medium">{value}</dd>
          </div>
        ))}
      </dl>

      <section className="mt-5 rounded-xl border border-border-light p-4">
        <p className="text-xs text-text-tertiary">Баланс</p>
        <p className="mb-3 text-xl font-semibold">{user.balance_somoni.toFixed(2)} сомони</p>
        <form className="flex gap-2" onSubmit={(e) => {
          e.preventDefault();
          act(async () => { onChange(await adminApi.addBalance(user.id, sum, "админ-консоль")); setAmount(""); }, `Баланс пополнен на ${sum} сомони`);
        }}>
          <input value={amount} onChange={(e) => setAmount(e.target.value)} inputMode="decimal" placeholder="Сумма, сомони" aria-label="Сумма пополнения" className={FIELD} />
          <button type="submit" disabled={busy || !(sum > 0) || !Number.isFinite(sum)} className={PRIMARY}>Пополнить</button>
        </form>
      </section>

      <div className="mt-4 grid grid-cols-2 gap-2">
        <Link href={`/admin/materials?owner=${user.id}`} className={BUTTON}><FileText className="h-4 w-4" /> Материалы</Link>
        <button type="button" onClick={onSms} disabled={!user.phone} className={BUTTON}><MessageSquare className="h-4 w-4" /> SMS</button>
        <button type="button" disabled={busy} className={BUTTON}
          onClick={() => act(async () => onChange(await adminApi.setPremium(user.id, !user.is_premium)), user.is_premium ? "Premium снят" : "Premium выдан")}>
          {user.is_premium ? "Снять premium" : "Выдать premium"}
        </button>
        {!isSelf && (
          <button type="button" disabled={busy} onClick={() => setAsking("role")} className={BUTTON}>
            {isAdmin ? "Снять админа" : "Сделать админом"}
          </button>
        )}
      </div>
      {!isSelf && (
        <button type="button" disabled={busy} onClick={() => setAsking("remove")} className={`${DANGER} mt-6 w-full`}>
          <Trash2 className="h-4 w-4" /> Удалить пользователя
        </button>
      )}

      {asking === "role" && (
        <Confirm busy={busy} onClose={() => setAsking(null)}
          title={isAdmin ? "Снять права администратора?" : "Сделать администратором?"}
          text={isAdmin
            ? `${user.full_name} потеряет доступ к админ-панели и к проверке платежей.`
            : `${user.full_name} получит полный доступ к админ-панели: балансы, пользователи, материалы.`}
          action={isAdmin ? "Снять права" : "Сделать админом"}
          onConfirm={() => act(async () => onChange(await adminApi.setRole(user.id, isAdmin ? "user" : "admin")), "Роль изменена")} />
      )}
      {asking === "remove" && (
        <Confirm busy={busy} onClose={() => setAsking(null)} title="Удалить пользователя?"
          text={`${user.full_name}: аккаунт, баланс ${user.balance_somoni.toFixed(2)} сомони и все материалы (${user.material_count}) будут удалены без возможности восстановления.`}
          action="Удалить навсегда"
          onConfirm={() => act(async () => { await adminApi.removeUser(user.id); onRemoved(user); }, "Удалён")} />
      )}
    </Dialog>
  );
}
