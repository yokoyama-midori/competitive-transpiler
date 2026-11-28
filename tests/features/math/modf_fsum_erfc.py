# math.modf、math.fsum、math.erfc（yukicoder no0876、no2425、no2290、no8031 など）
import math

print(math.modf(3.75), math.modf(-3.75), math.modf(5.0), math.modf(-0.5), math.modf(float("inf")), math.modf(0.0))
print(math.fsum([0.1] * 10), sum([0.1] * 10), math.fsum([1e100, 1.0, -1e100]), math.fsum(range(5)), math.fsum((1.5, 2.5)))
print(math.fsum([0.1, 0.2, 0.3]), math.fsum([3, 4]), math.fsum([1e-20, 1.0, -1.0]))
print(math.erfc(0.0), math.erfc(1.0), math.erfc(-1.5), math.erfc(3.0), math.erfc(26.0))
