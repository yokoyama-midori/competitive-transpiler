# Fraction.is_integer と、math.floor、ceil、trunc に Fraction を渡す形（yukicoder no2954、no3307、no3362 など）
import math
from fractions import Fraction

f = Fraction(7, 2)
print(f.is_integer(), Fraction(4, 2).is_integer(), math.floor(f), math.ceil(f), math.floor(Fraction(-7, 2)), math.ceil(Fraction(-7, 2)), math.trunc(f))
print(math.floor(Fraction(5)), math.ceil(Fraction(5)), math.trunc(Fraction(-7, 2)))
