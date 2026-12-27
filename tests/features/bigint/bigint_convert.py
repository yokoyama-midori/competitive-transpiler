# Expected failure: conversion error
# Transpiler option: --bigint
# Arbitrary-precision integer conversion and comparison (str,
# int(str), hex, bin, oct, float, hash, comparisons)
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


acc = {k: 0 for k in ("str", "fromstr", "hex", "bin", "cmp", "hash", "float", "int_float")}
for _ in range(300):
    a, b = pick(), pick()
    s = str(a)
    acc["str"] = fold(acc["str"], len(s))
    acc["fromstr"] = fold(acc["fromstr"], int(s) + int(" " + s + " ") + int(s, 10))
    acc["hex"] = fold(acc["hex"], len(hex(a)) + int(hex(a), 16))
    acc["bin"] = fold(acc["bin"], len(bin(a)) + int(bin(a), 2))
    acc["cmp"] = fold(acc["cmp"], (a < b) * 4 + (a == b) * 2 + (a > b))
    acc["hash"] = fold(acc["hash"], hash(a))
    if a.bit_length() < 1000:
        f = float(a)
        acc["float"] = fold(acc["float"], int(f))
        acc["int_float"] = fold(acc["int_float"], int(f * 0.5))
for k, v in acc.items():
    print(k, v)

print(str(2 ** 100), hex(2 ** 100), oct(2 ** 100), bin(-(2 ** 70)))
print(int("123456789012345678901234567890"), int("-0x1f_ff", 16), int("  42  "), int("1_000_000"))
print(float(2 ** 70), float(-(2 ** 100)), int(1e22), int(-2.5e30), float(2 ** 1000))
print(hash(2 ** 61 - 1), hash(2 ** 100), hash(-(2 ** 100)), hash(-1), hash(2 ** 61))
print(2 ** 100 > 2 ** 99, 2 ** 100 == 2 ** 100, -(2 ** 100) < 5, 5 < 2 ** 100)
