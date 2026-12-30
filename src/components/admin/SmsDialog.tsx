"use client";

import { useState } from "react";
import { adminApi, ApiError, type AdminSmsResult, type AdminUserOut } from "@/lib/api";
import { Dialog, FIELD, MessageLine, PRIMARY, type Message } from "./ui";

const MAX_LENGTH = 480;

export default function SmsDialog({ users, onClose }: { users: AdminUserOut[]; onClose: () => void }) {
  const [text, setText] = useState("");
  const [sending, setSending] = useState(false);
  const [message, setMessage] = useState<Message>(null);
  const [results, setResults] = useState<AdminSmsResult[] | null>(null);
  const withPhone = users.filter((u) => u.phone);

  async function send() {
    setSending(true);
    setMessage(null);
    try {
      const report = await adminApi.sendBulkSms(withPhone.map((u) => u.id), text);
      setResults(report.results);
      setMessage(report.dry_run
        ? { ok: false, text: "На сервере включён SMS_DRY_RUN: ни одно сообщение не ушло." }
        : { ok: report.failed === 0, text: `Отправлено: ${report.sent}, не отправлено: ${report.failed}` });
    } catch (err) {
      setMessage({ ok: false, text: err instanceof ApiError ? err.message : "Не удалось отправить" });
    } finally {
      setSending(false);
    }
  }

  return (
    <Dialog title={users.length === 1 ? `SMS: ${users[0].full_name}` : `SMS: ${users.length} получателей`} onClose={onClose}>
      <MessageLine message={message} />
      {results ? (
        <ul className="divide-y divide-border-light text-sm">
          {results.map((r) => (
            <li key={r.user_id} className="flex items-start justify-between gap-3 py-2">
              <span className="min-w-0"><span className="block truncate">{r.full_name}</span><span className="text-xs text-text-tertiary">{r.phone ?? "нет номера"}</span></span>
              <span className={`text-right text-xs font-medium ${r.sent ? "text-emerald-700" : "text-red-700"}`}>{r.sent ? "отправлено" : r.error ?? "ошибка"}</span>
            </li>
          ))}
        </ul>
      ) : (
        <>
          <textarea autoFocus value={text} onChange={(e) => setText(e.target.value)} maxLength={MAX_LENGTH} rows={4}
            placeholder="Текст сообщения" aria-label="Текст сообщения" className={FIELD} />
          <div className="mt-3 flex flex-wrap items-center justify-between gap-3">
            <span className="text-xs text-text-tertiary">
              {text.length}/{MAX_LENGTH}{withPhone.length < users.length && ` · без номера: ${users.length - withPhone.length}`}
            </span>
            <button type="button" onClick={send} disabled={sending || !text.trim() || withPhone.length === 0} className={PRIMARY}>
              {sending ? "Отправка…" : `Отправить (${withPhone.length})`}
            </button>
          </div>
        </>
      )}
    </Dialog>
  );
}
