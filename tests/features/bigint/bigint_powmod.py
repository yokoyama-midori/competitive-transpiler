# 変換のオプション: --int-overflow=promote
# pow(a, e, m): 法が 63 ビット以下（奇数と偶数）、1、負、巨大。指数が 0、大きい値、負。底が負、法より大きい
_s = 88172645463325252


def rnd64():
    """決定的な乱数（xorshift64）"""
    global _s
    x = _s
    x ^= (x << 13) & 0xFFFFFFFFFFFFFFFF
    x ^= x >> 7
    x ^= (x << 17) & 0xFFFFFFFFFFFFFFFF
    _s = x
    return x


mods = [1, 2, 3, 4, 7, 8, 9, 10, 255, 256, 1000000007, 998244353, (1 << 61) - 1, (1 << 62) - 57, (1 << 62) + 135,
        (1 << 63) - 25, (1 << 63) - 1, 1 << 62, 1 << 63, (1 << 64) - 59, (1 << 64) + 13, (1 << 100) + 277, 3 ** 80]
mods += [rnd64() | 1 for _ in range(6)] + [rnd64() & ~1 for _ in range(6)]
bases = [0, 1, 2, 3, 5, -1, -2, -7, 123456789, (1 << 62) + 5, -(1 << 62) - 5, (1 << 70) + 3, -(1 << 70) - 3]
bases += [rnd64() for _ in range(4)]
exps = [0, 1, 2, 3, 10, 64, 1000, (1 << 31) + 7, (1 << 62) + 1, (1 << 63) + 5, (1 << 70) + 9, rnd64()]

acc = 0
for m in mods:
    row = []
    for b in bases:
        for e in exps:
            r = pow(b, e, m)
            assert 0 <= r < m
            row.append(r)
            acc = (acc * 1000003 + r) % 1000000007
    print(m, len(row), row[0], row[len(row) // 2], row[-1])
print(acc)

# 負の法（結果は、法と同じ符号）と、負の指数（逆元）
for m in (-7, -(1 << 62) - 1, -1000000007):
    print(m, pow(3, 5, m), pow(-3, 5, m), pow(2, 0, m))
for m in (7, 1000000007, (1 << 61) - 1, (1 << 70) + 25):
    print(m, pow(3, -1, m), pow(5, -3, m), pow(3, -1, m) * 3 % m)
