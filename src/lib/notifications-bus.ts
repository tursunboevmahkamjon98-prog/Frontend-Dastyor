/* NotificationBell polls the backend on its own 20s timer. This event lets
 * it refresh its badge immediately after it marks notifications read,
 * instead of waiting out that poll interval. */
export const NOTIFICATIONS_CHANGED_EVENT = "notifications:changed";

export function notifyNotificationsChanged() {
  window.dispatchEvent(new Event(NOTIFICATIONS_CHANGED_EVENT));
}
