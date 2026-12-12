# Classify special values and distinguish signs even for zero and NaN.
import math

vals = [0.0, -0.0, 0.75, -0.75, 1e305, float("inf"), float("-inf"), float("nan")]
for v in vals:
    print(v, math.isinf(v), math.isnan(v), math.isfinite(v))
    print(math.copysign(-7.5, v), math.copysign(0.0, v))
print(math.isinf(7), math.isnan(7), math.isfinite(7), math.isfinite(False))
print(math.copysign(9, -2), math.copysign(float("inf"), -2))
print(math.isinf(5e307 * 4), math.isnan(float("inf") - float("inf")), math.isfinite(-5e307 * 4))
