export function lastSeen(iso: string | null): { text: string; active: boolean } {
  if (!iso) return { text: "никогда", active: false };
  const minutes = Math.floor((Date.now() - new Date(iso).getTime()) / 60_000);
  const active = minutes <= 7 * 24 * 60;
  if (minutes < 1) return { text: "только что", active };
  if (minutes < 60) return { text: `${minutes} мин назад`, active };
  if (minutes < 24 * 60) return { text: `${Math.floor(minutes / 60)} ч назад`, active };
  return { text: `${Math.floor(minutes / 1440)} дн назад`, active };
}
