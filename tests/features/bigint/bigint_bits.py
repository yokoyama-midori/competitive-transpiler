# Expected failure: conversion error
# Transpiler option: --bigint
# Arbitrary-precision integer shifts and bitwise operations
# (<<, >>, &, |, ^, ~, bit_length, bit_count). Negative numbers
# are treated as infinitely many two's-complement digits.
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


acc = {k: 0 for k in ("lshift", "rshift", "and", "or", "xor", "invert", "bit_length", "bit_count")}
for _ in range(500):
    a, b = pick(), pick()
    n = rnd64() % 200
    acc["lshift"] = fold(acc["lshift"], a << n)
    acc["rshift"] = fold(acc["rshift"], a >> n)
    acc["and"] = fold(acc["and"], a & b)
    acc["or"] = fold(acc["or"], a | b)
    acc["xor"] = fold(acc["xor"], a ^ b)
    acc["invert"] = fold(acc["invert"], ~a)
    acc["bit_length"] = fold(acc["bit_length"], a.bit_length())
    acc["bit_count"] = fold(acc["bit_count"], a.bit_count())
for k, v in acc.items():
    print(k, v)

print(1 << 100, -1 << 100, (1 << 100) >> 99, -(1 << 100) >> 101, -5 >> 1, -1 >> 1000)
print((1 << 70) & -(1 << 70), (-(1 << 70)) | 1, (1 << 70) ^ -1, ~(1 << 70), ~-(1 << 70))
print((2 ** 130 - 1).bit_count(), (2 ** 130).bit_length(), (-(2 ** 130)).bit_length())
