from fractions import Fraction

a = Fraction(3, 4)
b = Fraction(2, 6)
print(a, b, repr(a), repr(b))
print(a + b, a - b, a * b, a / b)
print(a // b, a % b, -a, abs(-a), a ** 2, a ** -1)
print(a > b, a == Fraction(6, 8), a != b, a <= b, a >= 1, a < 1)
print(a.numerator, a.denominator, b.numerator, b.denominator)
print(Fraction(5), Fraction(0), Fraction(-3, 9), Fraction(4, -6))
print(Fraction(), bool(Fraction(0)), bool(a))
