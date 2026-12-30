import type { Locale } from "./messages";

/* The questions of the create form. `ai` is what the model receives; the
 * labels are what the teacher sees. */

type Text = Record<Locale, string>;
export interface Option { id: string; label: Text; ai: string }
export interface Question {
  id: "purpose" | "level" | "known" | "duration" | "classSize" | "equipment" | "emphasis" | "include";
  step: 2 | 3;
  title: Text;
  /** Name of the line the model reads. */
  ai: string;
  multi?: boolean;
  options: Option[];
}

const o = (id: string, tg: string, ru: string, en: string, ai: string): Option => ({ id, label: { tg, ru, en }, ai });

export const QUESTIONS: Question[] = [
  {
    id: "purpose", step: 2, ai: "What the material is for",
    title: { tg: "Мавод барои чӣ лозим аст?", ru: "Для чего нужен материал?", en: "What is the material for?" },
    options: [
      o("new", "Мавзӯи нав", "Новая тема", "New topic", "explaining a new topic for the first time"),
      o("practice", "Мустаҳкамкунӣ", "Закрепление", "Practice", "practising and consolidating a topic already explained; short theory, many tasks"),
      o("review", "Такрор", "Повторение", "Revision", "revision: the main points of the topic and typical mistakes"),
      o("control", "Санҷиши дониш", "Проверка знаний", "Assessment", "checking knowledge: tasks and criteria, almost no theory"),
      o("open", "Дарси кушод", "Открытый урок", "Open lesson", "an open lesson watched by colleagues: clear stages, active work of pupils, visible result"),
      o("extra", "Дарси иловагӣ", "Доп. занятие", "Extra class", "an extra class for motivated pupils: deeper tasks on the same topic"),
    ],
  },
  {
    id: "level", step: 2, ai: "Class level",
    title: { tg: "Сатҳи синф", ru: "Уровень класса", en: "Class level" },
    options: [
      o("weak", "Суст", "Слабый", "Low", "weak: very simple words, small steps, many easy examples"),
      o("mixed", "Гуногун", "Смешанный", "Mixed", "mixed: main part for everyone, one harder task for strong pupils"),
      o("strong", "Қавӣ", "Сильный", "High", "strong: fewer basics, harder tasks that need reasoning"),
    ],
  },
  {
    id: "known", step: 2, ai: "What pupils already know",
    title: { tg: "Хонандагон мавзӯъро медонанд?", ru: "Что ученики уже знают?", en: "What do pupils already know?" },
    options: [
      o("none", "Бори аввал", "Впервые", "First time", "they meet the topic for the first time"),
      o("some", "Каме медонанд", "Немного знают", "A little", "they know the basic terms"),
      o("well", "Хуб медонанд", "Хорошо знают", "Well", "they know the topic; do not repeat the basics at length"),
    ],
  },
  {
    id: "duration", step: 2, ai: "Lesson length",
    title: { tg: "Давомнокии дарс", ru: "Длительность урока", en: "Lesson length" },
    options: [
      o("35", "35 дақ.", "35 мин", "35 min", "35 minutes"),
      o("40", "40 дақ.", "40 мин", "40 min", "40 minutes"),
      o("45", "45 дақ.", "45 мин", "45 min", "45 minutes"),
      o("90", "90 дақ.", "90 мин", "90 min", "90 minutes"),
    ],
  },
  {
    id: "classSize", step: 2, ai: "Class size",
    title: { tg: "Шумораи хонандагон", ru: "Сколько учеников", en: "Class size" },
    options: [
      o("s", "То 20", "До 20", "Up to 20", "up to 20 pupils"),
      o("m", "20–30", "20–30", "20–30", "20-30 pupils"),
      o("l", "Зиёда аз 30", "Больше 30", "Over 30", "more than 30 pupils"),
    ],
  },
  {
    id: "equipment", step: 2, multi: true, ai: "Equipment in the classroom (use nothing else)",
    title: { tg: "Дар синф чӣ ҳаст?", ru: "Что есть в классе?", en: "What does the classroom have?" },
    options: [
      o("board", "Тахта", "Доска", "Board", "blackboard"),
      o("projector", "Проектор", "Проектор", "Projector", "projector"),
      o("pc", "Компютерҳо", "Компьютеры", "Computers", "computers for pupils"),
      o("lab", "Лаборатория", "Лаборатория", "Laboratory", "laboratory equipment"),
      o("print", "Принтер", "Принтер", "Printer", "printed handouts"),
    ],
  },
  {
    id: "emphasis", step: 3, multi: true, ai: "Give most attention to",
    title: { tg: "Ба чӣ бештар диққат диҳем?", ru: "На что сделать упор?", en: "What should get the most attention?" },
    options: [
      o("theory", "Шарҳи назария", "Объяснение теории", "Theory", "clear explanation of the theory"),
      o("tasks", "Ҳалли масъала", "Решение задач", "Solving tasks", "solving tasks step by step"),
      o("lab", "Таҷриба", "Опыты", "Experiments", "a simple experiment or observation"),
      o("life", "Мисол аз ҳаёт", "Примеры из жизни", "Real-life examples", "examples from everyday life"),
      o("talk", "Муҳокима", "Обсуждение", "Discussion", "discussion and questions to the class"),
      o("terms", "Истилоҳот", "Термины", "Terms", "learning the terms"),
    ],
  },
  {
    id: "include", step: 3, multi: true, ai: "Must be included",
    title: { tg: "Чиро ҳатман илова кунем?", ru: "Что обязательно включить?", en: "What must be included?" },
    options: [
      o("home", "Вазифаи хонагӣ", "Домашнее задание", "Homework", "homework"),
      o("group", "Кори гурӯҳӣ", "Работа в группах", "Group work", "group work"),
      o("marks", "Меъёри баҳогузорӣ", "Критерии оценок", "Marking criteria", "marking criteria"),
      o("levels", "Супориши сатҳҳои гуногун", "Задания по уровням", "Tasks by level", "tasks for weak, average and strong pupils"),
      o("answers", "Ҷавобҳо", "Ответы", "Answers", "answers to all tasks"),
    ],
  },
];

export type Answers = Record<Question["id"], string[]>;

export const DEFAULT_ANSWERS: Answers = {
  purpose: ["new"], level: ["mixed"], known: ["none"], duration: ["45"], classSize: ["m"],
  equipment: ["board"], emphasis: ["theory", "tasks"], include: ["home", "marks"],
};

/** Index into LEVELS (easy, medium, hard) that matches the class level. */
export function difficultyIndex(answers: Answers): number {
  return { weak: 0, mixed: 1, strong: 2 }[answers.level[0]] ?? 1;
}

/** The teacher's answers as the text the model follows. */
export function answersForAi(answers: Answers, goal: string, wishes: string, topics: string[], index: number): string {
  const lines = QUESTIONS.flatMap((q) => {
    const chosen = q.options.filter((x) => answers[q.id].includes(x.id)).map((x) => x.ai);
    return chosen.length ? [`${q.ai}: ${chosen.join("; ")}`] : [];
  });
  const left = QUESTIONS.find((q) => q.id === "include")!.options.filter((x) => !answers.include.includes(x.id));
  if (left.length) lines.push(`Not asked for (leave out or keep empty): ${left.map((x) => x.ai).join("; ")}`);
  if (goal.trim()) lines.push(`After the lesson pupils must be able to: ${goal.trim().slice(0, 400)}`);
  if (wishes.trim()) lines.push(`The teacher's own wishes: ${wishes.trim().slice(0, 600)}`);
  if (topics.length > 1) {
    lines.push(`This is lesson ${index + 1} of ${topics.length} in a series: ${topics.join(" | ")}. Write only this lesson, do not repeat the others.`);
  }
  return lines.join("\n");
}
