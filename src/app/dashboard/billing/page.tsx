"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import Link from "next/link";
import { ArrowLeft, Clock3, Send, Wallet } from "lucide-react";
import { billingApi, type BillingTopupRequest } from "@/lib/api";
import { useT, useLocale } from "@/lib/i18n";
import type { MessageKey } from "@/lib/messages";

// Top-ups go through the Telegram bot only: the teacher sends the receipt
// there and the admin gets it at once with approve/reject buttons.
const BOT_URL = "https://t.me/Rahnamorahnamobot";

const botText = {
  tg: {
    title: "Пур кардан тавассути Telegram",
    desc: "Тезтарин роҳ: ботро кушоед, маблағро интихоб кунед ва чекро фиристед.",
    button: "Кушодани боти Rahnamo",
    eta: "Пас аз фиристодани чек пул аз 1 то 30 дақиқа ба ҳисоби шумо ворид мешавад.",
  },
  ru: {
    title: "Пополнение через Telegram",
    desc: "Самый быстрый способ: откройте бота, выберите сумму и отправьте чек.",
    button: "Открыть бота Rahnamo",
    eta: "После отправки чека деньги поступят на счёт в течение 1–30 минут.",
  },
  en: {
    title: "Top up via Telegram",
    desc: "The fastest way: open the bot, choose an amount and send the receipt.",
    button: "Open the Rahnamo bot",
    eta: "After you send the receipt, the money reaches your account within 1–30 minutes.",
  },
} as const;

const statusKey: Record<string, MessageKey> = {
  pending: "billing.statusPending",
  awaiting_receipt: "billing.statusAwaitingReceipt",
  needs_info: "billing.statusNeedsInfo",
  approved: "billing.statusApproved",
  rejected: "billing.statusRejected",
  cancelled: "billing.statusCancelled",
};

export default function BillingPage() {
  const t = useT();
  const { locale } = useLocale();
  const bot = botText[locale as keyof typeof botText] ?? botText.tg;
  const [balance, setBalance] = useState<number | null>(null);
  const [history, setHistory] = useState<BillingTopupRequest[]>([]);
  const [error, setError] = useState("");

  const load = useCallback(
    () =>
      Promise.all([billingApi.balance(), billingApi.topupHistory()]).then(
        ([b, requests]) => {
          setBalance(b.balance_somoni);
          setHistory(requests);
        }
      ),
    []
  );

  // Read the translator through a ref so a language switch does not restart polling.
  const tRef = useRef(t);
  useEffect(() => {
    tRef.current = t;
  });

  useEffect(() => {
    load().catch(() => setError(tRef.current("billing.loadFailed")));
    const timer = window.setInterval(() => { load().catch(() => undefined); }, 20000);
    return () => window.clearInterval(timer);
  }, [load]);

  return <main className="mx-auto max-w-5xl px-4 py-6 sm:px-6 lg:py-10">
    <div className="mb-7 flex items-center gap-3">
      <Link href="/dashboard/profile" aria-label={t("common.back")} className="grid h-10 w-10 place-items-center rounded-2xl border border-border-light bg-white text-text-secondary shadow-[0_2px_0_0_var(--color-border-light)] transition-all duration-150 hover:-translate-y-0.5"><ArrowLeft size={18}/></Link>
      <div><p className="text-sm font-semibold text-text-primary">{t("billing.title")}</p><p className="text-xs text-text-tertiary">{t("billing.subtitle")}</p></div>
    </div>

    <div className="grid gap-6 lg:grid-cols-[1.1fr_.9fr]">
      <section className="space-y-5">
        <div className="relative overflow-hidden rounded-[28px] bg-gradient-to-br from-primary-light via-primary to-primary-dark p-6 text-white shadow-[0_4px_0_0_var(--color-primary-dark),0_20px_40px_-12px_rgba(220,38,38,0.4)]">
          <div className="pointer-events-none absolute -right-8 -top-10 h-40 w-40 rounded-full bg-white/10 blur-2xl"/><div className="pointer-events-none absolute bottom-0 right-20 h-20 w-20 rounded-full bg-black/10 blur-2xl"/>
          <div className="relative flex items-center gap-3"><div className="grid h-12 w-12 place-items-center rounded-2xl bg-white/15 shadow-[inset_0_1px_1px_rgba(255,255,255,0.3)]"><Wallet size={22}/></div><div><p className="text-sm text-white/70">{t("billing.current")}</p><p className="text-3xl font-bold tracking-tight">{balance === null ? "—" : `${balance.toFixed(2)} ${t("nav.somoni")}`}</p></div></div>
          <p className="relative mt-5 max-w-sm text-sm leading-6 text-white/75">{t("billing.heroDesc")}</p>
        </div>

        <div className="rounded-[28px] border border-[#229ED9]/30 bg-[#229ED9]/5 p-5 shadow-[0_3px_0_0_rgba(34,158,217,0.15)] sm:p-7">
          <div className="flex items-center gap-3"><div className="grid h-11 w-11 place-items-center rounded-2xl bg-[#229ED9] text-white"><Send size={20}/></div><div><h2 className="font-semibold text-text-primary">{bot.title}</h2><p className="text-xs text-text-tertiary">{bot.desc}</p></div></div>
          <a href={BOT_URL} target="_blank" rel="noopener noreferrer" className="mt-5 flex w-full items-center justify-center gap-3 rounded-2xl bg-[#229ED9] px-5 py-4 text-base font-bold text-white shadow-[0_4px_0_0_#1b7fae,0_12px_24px_-6px_rgba(34,158,217,0.45)] transition-all duration-150 hover:-translate-y-0.5 active:translate-y-0.5 active:shadow-[0_1px_0_0_#1b7fae]"><Send size={22}/><span className="flex flex-col items-start leading-tight"><span>{bot.button}</span><span className="text-sm font-medium text-white/85">@Rahnamorahnamobot</span></span></a>
          <p className="mt-3 text-center text-xs text-text-secondary">⏱ {bot.eta}</p>
        </div>

        {error && <p role="alert" className="rounded-xl bg-primary-50 px-4 py-3 text-sm text-primary-dark">{error}</p>}
      </section>

      <aside className="rounded-[28px] border border-border-light bg-white p-5 shadow-[0_3px_0_0_var(--color-border-light),0_18px_36px_-14px_rgba(0,0,0,0.08)] sm:p-7">
        <div className="mb-5 flex items-center gap-3"><div className="grid h-10 w-10 place-items-center rounded-2xl bg-lecture-bg text-lecture-icon shadow-[inset_0_-2px_3px_rgba(0,0,0,0.06),inset_0_1px_1px_rgba(255,255,255,0.8)]"><Clock3 size={19}/></div><div><h2 className="font-semibold text-text-primary">{t("billing.history")}</h2><p className="text-xs text-text-tertiary">{t("billing.historySubtitle")}</p></div></div>
        {history.length === 0 ? <div className="rounded-2xl border border-dashed border-border-light bg-surface-muted px-4 py-8 text-center text-sm text-text-tertiary">{t("billing.noRequests")}</div> : <ul className="space-y-3">{history.slice(0, 5).map((item) => <li key={item.id} className="rounded-2xl border border-border-light bg-white p-4 shadow-[0_2px_0_0_var(--color-border-light)]">
          <div className="flex items-start justify-between gap-3"><div><p className="font-semibold text-text-primary">{item.requested_somoni.toFixed(2)} {t("nav.somoni")}</p><p className="mt-1 text-xs text-text-tertiary">{item.note || t("billing.formTitle")}</p></div><span className={`shrink-0 rounded-full px-2.5 py-1 text-[11px] font-semibold ${item.status === "approved" ? "bg-success/10 text-success" : item.status === "rejected" ? "bg-primary-50 text-primary-dark" : "bg-lecture-bg text-lecture-icon"}`}>{statusKey[item.status] ? t(statusKey[item.status]) : item.status}</span></div>
          <p className="mt-3 text-[11px] text-text-tertiary">{new Date(item.created_at).toLocaleString(locale)}</p>
          {item.admin_note && <p className="mt-2 text-xs text-text-secondary">{t("billing.adminNote")}{item.admin_note}</p>}
        </li>)}</ul>}
      </aside>
    </div>
  </main>;
}
