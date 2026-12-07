import math

print(math.isclose(0.1 + 0.2, 0.3))
print(math.isclose(1.0, 1.1), math.isclose(1.0, 1.1, rel_tol=0.2))
print(math.isclose(1.0, 1.0000000001, abs_tol=1e-9))
