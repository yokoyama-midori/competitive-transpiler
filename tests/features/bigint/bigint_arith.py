# Expected failure: conversion error
# Transpiler option: --bigint
import math
# Arbitrary-precision integer arithmetic (+, -, *, //, %, divmod,
# **, pow, gcd). Random values are deterministic; print a
# checksum per operation.
_M = (1 << 61) - 1
_s = 88172645463325252


def rnd64():
    """Deterministic random generator (xorshift64).
    Independent of the random module.
    """
    global _s
    x = _s
    x ^= (x << 13) & 0xFFFFFFFFFFFFFFFF
    x ^= x >> 7
    x ^= (x << 17) & 0xFFFFFFFFFFFFFFFF
    _s = x
    return x


def big(limbs):
    """A huge integer formed by joining `limbs` 64-bit values
    (sign chosen at random). May be zero.
    """
    n = 0
    for _ in range(limbs):
        n = (n << 64) | rnd64()
    return -n if rnd64() & 1 else n


def pick():
    """Choose the size with a bias (0, 1, or 2 limbs, around limb
    boundaries, or tens of limbs).
    """
    r = rnd64() % 12
    if r == 0:
        return 0
    if r == 1:
        return (1 << (rnd64() % 130)) + (rnd64() % 3) - 1
    if r == 2:
        return -(1 << (60 + rnd64() % 6)) + (rnd64() % 3) - 1
    return big(1 + rnd64() % (1 if r < 5 else 3 if r < 9 else 40) )


def fold(acc, v):
    return (acc * 1000003 + hash(v)) % _M


acc = {k: 0 for k in ("add", "sub", "mul", "floordiv", "mod", "divmod", "pow", "powmod", "gcd", "neg", "abs")}
for _ in range(400):
    a, b = pick(), pick()
    acc["add"] = fold(acc["add"], a + b)
    acc["sub"] = fold(acc["sub"], a - b)
    acc["mul"] = fold(acc["mul"], a * b)
    acc["neg"] = fold(acc["neg"], -a)
    acc["abs"] = fold(acc["abs"], abs(a))
    if b != 0:
        acc["floordiv"] = fold(acc["floordiv"], a // b)
        acc["mod"] = fold(acc["mod"], a % b)
        q, r = divmod(a, b)
        acc["divmod"] = fold(fold(acc["divmod"], q), r)
    acc["pow"] = fold(acc["pow"], a ** (abs(b) % 7))
    m = pick()
    if m != 0:
        acc["powmod"] = fold(acc["powmod"], pow(a, abs(b) % 1000, m))
    acc["gcd"] = fold(acc["gcd"], math.gcd(a, b))
for k, v in acc.items():
    print(k, v)

# Fixed values (with more than 64 bits)
x = 2 ** 200 + 12345
y = 3 ** 100
print(x, y)
print(x * y, x // y, x % y, divmod(-x, y), pow(x, 5, y))
print(1000000007 ** 8, (-7) ** 41, 10 ** 50 // 7, -(10 ** 50) // 7, (-(10 ** 50)) % 7)
