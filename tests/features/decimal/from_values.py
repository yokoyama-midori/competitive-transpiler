from decimal import Decimal

print(Decimal(0.1))
print(Decimal(1.5), Decimal(-2.0), Decimal(1e22), Decimal(5e-324) > 0)
print(Decimal(" 42 "), Decimal("+7"), Decimal("1_000"), Decimal(".5"), Decimal("5."), Decimal("00012"))
print(Decimal(), Decimal(Decimal("2.50")))
ds = list(map(Decimal, "1.5 2.25 3".split()))
print(ds, sum(ds), len(ds))
v, t = map(Decimal, "10 4".split())
print(v / t, v // t, v % t)
print({Decimal("1.0"): "a"}.get(Decimal("1.00")))
print(len({Decimal("1.0"), Decimal("1.00"), Decimal("2")}))
