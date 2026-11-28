from fractions import Fraction

x1, y1 = map(Fraction, input().split())
x2, y2 = map(Fraction, input().split())
slope = (y2 - y1) / (x2 - x1)
print(slope, slope.numerator, slope.denominator)
print(Fraction(int(input()), 7))
