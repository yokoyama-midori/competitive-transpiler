import decimal
from decimal import Decimal, getcontext, ROUND_HALF_UP, ROUND_FLOOR, ROUND_CEILING, ROUND_HALF_EVEN

getcontext().prec = 50
print(Decimal(1) / Decimal(7))
print(Decimal(2).sqrt())
getcontext().prec = 10
print(Decimal(1) / Decimal(7))
print(Decimal(2).sqrt())
print(Decimal("123456789.123456789") + Decimal("0.000000001"))
getcontext().prec = 28
print(Decimal("2.675").quantize(Decimal("0.01")))
print(Decimal("2.675").quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))
print(Decimal("2.5").quantize(Decimal("1")), Decimal("3.5").quantize(Decimal("1")))
print(Decimal("2.5").quantize(Decimal("1"), rounding=ROUND_HALF_UP))
print(Decimal("2.51").quantize(Decimal("0.1"), rounding=ROUND_FLOOR))
print(Decimal("2.51").quantize(Decimal("0.1"), rounding=decimal.ROUND_CEILING))
print(Decimal("-2.51").quantize(Decimal("0.1"), rounding=ROUND_FLOOR))
print(Decimal("-2.51").quantize(Decimal("0.1"), rounding=ROUND_CEILING))
print(Decimal(1234).quantize(Decimal("1E1")), Decimal(15).quantize(Decimal("1E1"), rounding=ROUND_HALF_UP))
print(Decimal("0.5").to_integral(), Decimal("1.5").to_integral(), Decimal("7.49").to_integral_value())
print(Decimal("1.2300").normalize(), Decimal("100").normalize(), Decimal("0.00").normalize())
print(ROUND_HALF_UP, decimal.ROUND_FLOOR)
print(round(Decimal("2.5")), round(Decimal("3.5")), round(Decimal("-2.5")))
import math
print(math.floor(Decimal("2.7")), math.ceil(Decimal("2.2")), math.trunc(Decimal("-2.7")))
d = Decimal("10")
print(d.sqrt(), Decimal("0.25").sqrt(), Decimal(16).sqrt(), Decimal("1e-3").sqrt())
