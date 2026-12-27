# Transpiler option: --bigint
# // and % with constants (literals and constant globals): small
# integers, values near 2^62, huge integers, negative numbers,
# and negative constants.
MOD = 998244353
NEG = -1000000007
BIG = (1 << 62) + 7
_s = 2463534242


def rnd():
    global _s
    x = _s
    x ^= (x << 13) & 0xFFFFFFFF
    x ^= x >> 17
    x ^= (x << 5) & 0xFFFFFFFF
    _s = x
    return x


values = [0, 1, -1, 7, -7, MOD, -MOD, MOD - 1, MOD + 1, (1 << 62) - 1, 1 << 62, -(1 << 62), -(1 << 62) - 1,
          (1 << 63) - 1, 1 << 63, -(1 << 63), 1 << 64, (1 << 100) + 3, -(1 << 100) - 3]
values += [(rnd() << 32 | rnd()) * (1 if rnd() % 2 else -1) for _ in range(20)]
values += [((rnd() << 64) | (rnd() << 32) | rnd()) * (1 if rnd() % 2 else -1) for _ in range(10)]

acc = 0
for x in values:
    a = [x // 7, x % 7, x // -7, x % -7, x // MOD, x % MOD, x // NEG, x % NEG, x // 1, x % 1, x // -1, x % -1,
         x // BIG, x % BIG, x // 3000000000, x % 3000000000, x // (10 ** 9 + 7), x % (10 ** 9 + 7)]
    for v in a:
        acc = (acc * 1000003 + v) % 1000000007
    print(x % 1000, a[4], a[5], a[6], a[7], a[12], a[13])
print(acc)
