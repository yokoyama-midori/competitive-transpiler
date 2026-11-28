from decimal import Decimal, getcontext, ROUND_HALF_UP

xs = [Decimal("3.14159"), Decimal("-2.5"), Decimal("0"), Decimal("-0.004"), Decimal("1234567.891"), Decimal("0.05"), Decimal("12")]
for x in xs:
    print(f"{x}", f"{x:.2f}", f"{x:.0f}", f"{x:10.3f}", f"{x:<10.1f}|", f"{x:^10.2f}|", f"{x:010.2f}", f"{x:+.1f}", f"{x: .1f}")
print(f"{Decimal(1) / Decimal(3):.32f}")
print(format(Decimal("2.5"), ".0f"), format(Decimal("3.5"), ".0f"), format(Decimal("2.675"), ".2f"))
print(f"{Decimal('1E+3'):.1f}", f"{Decimal('1.5E-8'):f}", f"{Decimal('7'):f}")
getcontext().rounding = ROUND_HALF_UP
print(f"{Decimal('2.5'):.0f}", f"{Decimal('0.125'):.2f}", Decimal("2.5").quantize(Decimal("1")))
d = Decimal("2.2")
print(d.__ceil__(), d.__floor__(), Decimal("-2.7").__trunc__())
