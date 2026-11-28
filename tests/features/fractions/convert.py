import math
from fractions import Fraction

print(Fraction("3/4"), Fraction(" 1.25 "), Fraction("-2"), Fraction("1e2"), Fraction("0.125"))
print(Fraction(0.5), Fraction(0.75), Fraction(-2.25), Fraction(Fraction(5, 10)))
print(math.floor(Fraction(7, 2)), math.ceil(Fraction(7, 2)), math.floor(Fraction(-7, 2)), math.ceil(Fraction(-7, 2)))
print(math.trunc(Fraction(-7, 2)), round(Fraction(5, 2)), round(Fraction(7, 2)), round(Fraction(-5, 2)), round(Fraction(1, 3)))
print(Fraction(1, 3).limit_denominator(2), Fraction(22, 7).limit_denominator(5), Fraction(3141592, 1000000).limit_denominator(100))
print(Fraction(3, 4).as_integer_ratio())
