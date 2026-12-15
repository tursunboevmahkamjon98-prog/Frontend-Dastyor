"use client";

import { useEffect, useState } from "react";
import { X } from "lucide-react";
import { notificationsApi, type NotificationOut } from "@/lib/api";
import { useT } from "@/lib/i18n";
import { NOTIFICATIONS_CHANGED_EVENT, notifyNotificationsChanged } from "@/lib/notifications-bus";

/* Shows the single OLDEST unread notification as a sticky top banner, one
 * at a time (so several new messages are seen in the order they arrived,
 * not all at once). Dismissing (X) marks that one notification read —
 * there is no separate "seen" flag to track, seeing it once *is* reading
 * it. If another unread one remains, it takes this one's place on the
 * next poll. Independent of NotificationBell's dropdown (which clears
 * everything at once) — either path is a valid way to acknowledge. */
export default function NotificationBanner() {
  const t = useT();
  const [current, setCurrent] = useState<NotificationOut | null>(null);
  const [dismissing, setDismissing] = useState(false);

  useEffect(() => {
    let cancelled = false;
    const poll = () => {
      notificationsApi
        .list()
        .then((items) => {
          if (cancelled) return;
          const unread = items.filter((n) => !n.is_read);
          const oldest = unread.length ? unread[unread.length - 1] : null;
          setCurrent((prev) => (prev && prev.id === oldest?.id ? prev : oldest));
        })
        .catch(() => undefined);
    };
    poll();
    const timer = window.setInterval(poll, 20000);
    // Catch up immediately if the bell's dropdown marked everything read,
    // instead of leaving this banner showing a now-stale message for up
    // to 20s.
    window.addEventListener(NOTIFICATIONS_CHANGED_EVENT, poll);
    return () => {
      cancelled = true;
      window.clearInterval(timer);
      window.removeEventListener(NOTIFICATIONS_CHANGED_EVENT, poll);
    };
  }, []);

  async function dismiss() {
    if (!current || dismissing) return;
    setDismissing(true);
    try {
      await notificationsApi.markRead(current.id);
      notifyNotificationsChanged();
    } catch {

    } finally {
      setCurrent(null);
      setDismissing(false);
    }
  }

  if (!current) return null;

  return (
    <div className="sticky top-0 z-30 flex items-center gap-3 bg-primary py-2.5 pl-4 pr-16 text-sm font-medium text-white lg:pr-20">
      <p className="flex-1 whitespace-pre-wrap break-words text-center">{current.body}</p>
      <button
        type="button"
        onClick={dismiss}
        disabled={dismissing}
        aria-label={t("notif.dismiss")}
        className="relative z-50 shrink-0 rounded-full p-1 transition hover:bg-white/15 disabled:opacity-50"
      >
        <X className="h-4 w-4" />
      </button>
    </div>
  );
}
