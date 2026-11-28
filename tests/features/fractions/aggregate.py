from fractions import Fraction

xs = [Fraction(1, 2), Fraction(1, 3), Fraction(1, 6), Fraction(2, 5)]
print(sum(xs), min(xs), max(xs), sorted(xs), sorted(xs, reverse=True))
total = 0
for x in xs:
    total += x
print(total, total == sum(xs))
d = {Fraction(1, 2): "half", Fraction(1, 3): "third"}
print(d[Fraction(2, 4)], Fraction(3, 9) in d, Fraction(1, 4) in d)
print({Fraction(1, 2), Fraction(2, 4), Fraction(1)}, len({Fraction(2, 1), 2}))
print([x * 2 for x in xs], (xs[0], xs[1]))
print(hash(Fraction(3)) == hash(3), hash(Fraction(1, 2)) == hash(Fraction(2, 4)))
