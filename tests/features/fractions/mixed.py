from fractions import Fraction

a = Fraction(1, 3)
print(a + 1, 2 - a, a * 3, 1 / a, a / 2, 3 // a, 5 % Fraction(3, 2))
print(a + 0.5, 2.5 * a, a / 0.5, a ** 0.5 > 0.5)
print(a == 1, Fraction(2) == 2, Fraction(1, 2) == 0.5, a < 1, a > 0, 1 > a, 0.2 < a)
print(float(a), int(Fraction(7, 2)), int(Fraction(-7, 2)))
