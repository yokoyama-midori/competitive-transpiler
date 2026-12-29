# Transpiler option: --bigint
# The range is short, but its members cannot be represented by int64_t.
n = 1 << 70
r = range(n, n + 3)
print(float(n) in r, float(-n) in r)
print(complex(n) in r, complex(n, 1) not in r)
print(float(n) in {n}, float(n) in {n + 1})
