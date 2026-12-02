from decimal import Decimal
from fractions import Fraction

def dec(s):
    return Decimal(s) or 0

def frac(flag):
    return Fraction(1, 2) if flag else 'none'

for s in ('0', '1', '0.5', '0.1', '-1'):
    x = dec(s)
    print(x == 0, x == 1, x == 0.5, x == 0.1, x == Decimal(s), x == Fraction(1, 2))
for flag in (True, False):
    x = frac(flag)
    print(x == 0.5, x == Fraction(1, 2), x == Decimal('0.5'), x == 'none')

def fractions(n):
    return Fraction(1, n) if n else 'none'

for n in (2, 10, 1024):
    x = fractions(n)
    print(x == 0.5, x == 0.1, x == 0.0009765625)
