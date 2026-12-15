/* NotificationBell and NotificationBanner each poll the backend on their
 * own 20s timer and have no shared state — this is the one wire between
 * them, so marking something read in one place (e.g. the banner's dismiss
 * button) makes the other (the bell's badge count) catch up immediately
 * instead of waiting out its own poll interval. */
export const NOTIFICATIONS_CHANGED_EVENT = "notifications:changed";

export function notifyNotificationsChanged() {
  window.dispatchEvent(new Event(NOTIFICATIONS_CHANGED_EVENT));
}
