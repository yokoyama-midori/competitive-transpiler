# Fraction.is_integer() and passing Fraction values to math.floor, math.ceil, and math.trunc
import math
from fractions import Fraction

f = Fraction(7, 2)
print(f.is_integer(), Fraction(4, 2).is_integer(), math.floor(f), math.ceil(f), math.floor(Fraction(-7, 2)), math.ceil(Fraction(-7, 2)), math.trunc(f))
print(math.floor(Fraction(5)), math.ceil(Fraction(5)), math.trunc(Fraction(-7, 2)))
