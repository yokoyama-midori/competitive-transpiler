import fractions
from fractions import Fraction as frac

p = fractions.Fraction(1, 4)
q = frac(1, 4)
print(p == q, p + q, frac(3, 4) * frac(4, 3))
