# math.isinf / isnan / isfinite / copysign（CPython 自身のテスト test_math 由来）
import math

inf = float("inf")
nan = float("nan")
for v in [0.0, -0.0, 1.5, -2.5, 1e308, inf, -inf, nan]:
    print(v, math.isinf(v), math.isnan(v), math.isfinite(v))
print(math.isinf(3), math.isnan(3), math.isfinite(3), math.isfinite(True))
print(math.copysign(1.0, -2.0), math.copysign(-3.0, 4.0), math.copysign(2.0, -0.0), math.copysign(0.0, -1.0))
print(math.copysign(5, -1), math.copysign(inf, -1.0), math.copysign(1.0, nan) == 1.0)
print(math.isinf(1e308 * 10), math.isnan(inf - inf), math.isfinite(-1e308 * 10))
