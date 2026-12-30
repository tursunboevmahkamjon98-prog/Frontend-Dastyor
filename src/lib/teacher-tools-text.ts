import type { Locale } from "./messages";

const tg = {
  error: "Хато шуд. Дубора кӯшиш кунед.", cancel: "Бекор кардан",
  variants: {
    title: "Вариантҳои тест", subtitle: "Саволҳо ва ҷавобҳо омехта мешаванд. Калиди ҳамаи вариантҳо дар саҳифаи охир аст.",
    button: "Вариантҳо", count: "Шумораи вариантҳо", sheet: "Варақаи ҷавобҳо барои ҳар вариант", free: "Ройгон",
  },
};

const ru: typeof tg = {
  error: "Ошибка. Попробуйте ещё раз.", cancel: "Отмена",
  variants: {
    title: "Варианты теста", subtitle: "Вопросы и ответы перемешиваются. Ключи ко всем вариантам на последней странице.",
    button: "Варианты", count: "Сколько вариантов", sheet: "Лист ответов к каждому варианту", free: "Бесплатно",
  },
};

const en: typeof tg = {
  error: "Something went wrong. Try again.", cancel: "Cancel",
  variants: {
    title: "Test variants", subtitle: "Questions and answers are shuffled. The keys to all variants are on the last page.",
    button: "Variants", count: "Number of variants", sheet: "Answer sheet for each variant", free: "Free",
  },
};

export const TOOLS_TEXT: Record<Locale, typeof tg> = { tg, ru, en };
