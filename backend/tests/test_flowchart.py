"""Only correct flowcharts are drawn.   python -m tests.test_flowchart"""
from app.figure_builder import build_figure, flow_steps

GOOD = [
    ["start:Оғоз", "in:Ададро ворид кун", "if:a > 0?", "yes:Чоп: мусбат", "no:Чоп: мусбат нест", "end:Анҷом"],
    ["start", "in:Введите число", "do:b = a * 2", "out:Вывести b", "end"],
    ["in:Read a", "if:a > 0?", "no:Print a", "yes:Print -a"],
]
BAD = [
    ["start", "in", "do", "out", "end"],
    ["start", "in", "do", "if", "yes/no", "out", "end"],
    ["Оғоз", "raqam > 0?", "Чопи мусбат", "Чопи манфӣ", "Интиҳо"],
    ["start:Оғоз", "if:a > 0?", "yes:Чоп a", "end:Анҷом"],
    ["start:Оғоз", "if:a > 0?", "do:b = 1", "yes:Чоп a", "no:Чоп b", "end:Анҷом"],
    ["start:Оғоз", "do:Амал", "yes:Чоп a", "no:Чоп b", "end:Анҷом"],
    [], None,
]
for values in GOOD:
    assert flow_steps(values) and build_figure("blok_sxema", values), values
for values in BAD:
    assert flow_steps(values) is None and build_figure("blok_sxema", values) is None, values
assert flow_steps(GOOD[1])[0] == ("start", "Начало") and flow_steps(GOOD[2])[-1] == ("end", "End")
print("flowchart checks passed")
