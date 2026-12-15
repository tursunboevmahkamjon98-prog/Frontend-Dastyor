"use client";

import { useEffect, useRef, useState } from "react";
import { Bell } from "lucide-react";
import { notificationsApi, type NotificationOut } from "@/lib/api";
import { useT, useLocale } from "@/lib/i18n";
import { NOTIFICATIONS_CHANGED_EVENT, notifyNotificationsChanged } from "@/lib/notifications-bus";

/* Fixed top-right corner on every dashboard page — there is no shared top
 * app-bar (desktop uses a left sidebar, mobile a bottom nav), so this is
 * the one spot that stays reachable on both. Polls the unread count every
 * 20s, the same interval the billing page already uses for its own
 * polling. Opening the dropdown marks everything read (standard bell UX —
 * the badge clears once you've looked), independent of the separate
 * one-at-a-time top banner (NotificationBanner) for the newest message. */
export default function NotificationBell() {
  const t = useT();
  const { locale } = useLocale();
  const [open, setOpen] = useState(false);
  const [count, setCount] = useState(0);
  const [items, setItems] = useState<NotificationOut[] | null>(null);
  const rootRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    const poll = () => notificationsApi.unreadCount().then((r) => setCount(r.count)).catch(() => undefined);
    poll();
    const timer = window.setInterval(poll, 20000);
    // NotificationBanner marks a notification read independently (its own
    // dismiss button) — without this, the badge would only catch up on the
    // next 20s poll instead of the moment the user dismisses it.
    window.addEventListener(NOTIFICATIONS_CHANGED_EVENT, poll);
    return () => {
      window.clearInterval(timer);
      window.removeEventListener(NOTIFICATIONS_CHANGED_EVENT, poll);
    };
  }, []);

  useEffect(() => {
    function onClickOutside(e: MouseEvent) {
      if (rootRef.current && !rootRef.current.contains(e.target as Node)) setOpen(false);
    }
    function onEscape(e: KeyboardEvent) {
      if (e.key === "Escape") setOpen(false);
    }
    document.addEventListener("mousedown", onClickOutside);
    document.addEventListener("keydown", onEscape);
    return () => {
      document.removeEventListener("mousedown", onClickOutside);
      document.removeEventListener("keydown", onEscape);
    };
  }, []);

  async function toggleOpen() {
    const next = !open;
    setOpen(next);
    if (next) {
      const list = await notificationsApi.list().catch(() => []);
      setItems(list);
      if (count > 0) {
        await notificationsApi.markAllRead().catch(() => undefined);
        setCount(0);
        notifyNotificationsChanged();
      }
    }
  }

  return (
    <div ref={rootRef} className="fixed right-3 top-3 z-40 lg:right-5 lg:top-5">
      <button
        type="button"
        onClick={toggleOpen}
        aria-label={t("notif.bellLabel")}
        className="relative grid h-11 w-11 place-items-center rounded-full border border-border-light bg-white text-text-secondary shadow-[0_3px_0_0_var(--color-border-light),0_10px_20px_-8px_rgba(0,0,0,0.15)] transition-all duration-150 hover:-translate-y-0.5 hover:text-primary"
      >
        <Bell className="h-5 w-5" />
        {count > 0 && (
          <span className="absolute -right-1 -top-1 flex h-5 min-w-5 items-center justify-center rounded-full bg-primary px-1 text-[11px] font-bold text-white shadow-[0_2px_0_0_var(--color-primary-dark)]">
            {count > 99 ? "99+" : count}
          </span>
        )}
      </button>

      {open && (
        <div className="absolute right-0 top-14 w-80 max-w-[calc(100vw-2rem)] overflow-hidden rounded-2xl border border-border-light bg-white shadow-[0_4px_0_0_var(--color-border-light),0_24px_48px_-16px_rgba(0,0,0,0.2)]">
          <div className="flex items-center justify-between border-b border-border-light px-4 py-3">
            <p className="text-sm font-semibold text-text-primary">{t("notif.bellLabel")}</p>
          </div>
          <div className="max-h-96 overflow-y-auto">
            {items === null ? (
              <p className="px-4 py-6 text-center text-sm text-text-tertiary">{t("common.loading")}</p>
            ) : items.length === 0 ? (
              <p className="px-4 py-6 text-center text-sm text-text-tertiary">{t("notif.empty")}</p>
            ) : (
              <ul className="divide-y divide-border-light">
                {items.map((n) => (
                  <li key={n.id} className={`px-4 py-3 text-sm ${n.is_read ? "text-text-secondary" : "font-medium text-text-primary"}`}>
                    <p className="whitespace-pre-wrap break-words">{n.body}</p>
                    <p className="mt-1 text-[11px] text-text-tertiary">{new Date(n.created_at).toLocaleString(locale)}</p>
                  </li>
                ))}
              </ul>
            )}
          </div>
        </div>
      )}
    </div>
  );
}
