# Transpiler option: --bigint
# Pass operator-module functions and builtins (sum, max, min,
# abs, hash, divmod, etc.) as functions.
# Compare against CPython for small integers, values near
# 2^62, huge integers, and negative numbers.
import functools
import operator

vals = [0, 1, -1, 7, -7, 12345, (1 << 62) - 1, 1 << 62, -(1 << 62) - 1, (1 << 63) + 5, 3 ** 50, -(5 ** 40)]
shifts = [0, 1, 5, 40, 70]

for a in vals:
    print(a % 1000,
          operator.add(a, 3), operator.sub(a, 3), operator.mul(a, 3) % 1000003,
          operator.floordiv(a, 7), operator.mod(a, 7), operator.floordiv(a, -7), operator.mod(a, -7),
          operator.and_(a, 255), operator.or_(a, 255), operator.xor(a, 255),
          -a, abs(a) % 1000003)

for a in vals:
    print([operator.lshift(a, s) % 1000000007 for s in shifts], [operator.rshift(a, s) for s in shifts])

print(functools.reduce(operator.mul, range(1, 40)))
print(functools.reduce(operator.add, vals))
print(functools.reduce(operator.xor, vals))
print(functools.reduce(operator.and_, [x | (1 << 90) for x in vals]))
print(list(map(sum, [vals, vals[:3], [10 ** 30, 10 ** 30]])))
print(list(map(max, [vals, vals[3:6]])), list(map(min, [vals, vals[3:6]])))
print(sorted(vals, key=abs)[:4], max(vals), min(vals), sum(vals), sum(vals, 10 ** 20))
print([hash(x) for x in vals])
print([divmod(x, 7) for x in vals[:6]], divmod(3 ** 50, -(10 ** 15)))
print([operator.truediv(x, 4) for x in vals[:7]], operator.truediv(10 ** 30, 3))
print(list(map(abs, vals[:5])))
