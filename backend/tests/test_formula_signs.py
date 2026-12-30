"""No sign of a formula disappears on a slide.   python -m tests.test_formula_signs"""
from app.export_builder import _math_plain

CASES = [
    (r"$6CO_{2} + 6H_{2}O \xrightarrow{light} C_{6}H_{12}O_{6} + 6O_{2}$", "6CO₂ + 6H₂O —(light)→ C₆H₁₂O₆ + 6O₂"),
    (r"$A \xrightarrow{} B$", "A → B"),
    (r"$N_2 + 3H_2 \rightleftharpoons 2NH_3$", "N₂ + 3H₂ ⇌ 2NH₃"),
    (r"$\ce{2H2 + O2 -> 2H2O}$", "2H₂ + O₂ → 2H₂O"),
    (r"$h = c \sin \alpha$", "h = c sin α"),
    (r"$\frac{1}{2} \div 3$", "(1/2) ÷ 3"),
    (r"$x \in A$", "x ∈ A"),
    (r"$30^{\circ}$", "30°"),
    (r"$v = 5\,\text{m/s}$", "v = 5 m/s"),
]
bad = [(a, _math_plain(a), b) for a, b in CASES if _math_plain(a) != b]
for row in bad:
    print("FAIL", row)
assert not bad
print("formula signs passed")
