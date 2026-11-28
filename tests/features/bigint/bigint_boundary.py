# 期待する失敗: ビルド失敗
# 変換のオプション: --int-overflow=promote
# 64 ビットの範囲を超える整数（昇格する位置の前後。階乗、フィボナッチ、累乗、累積）
_M = (1 << 61) - 1
_s = 88172645463325252


def rnd64():
    """決定的な乱数（xorshift64）。random モジュールに依らない。"""
    global _s
    x = _s
    x ^= (x << 13) & 0xFFFFFFFFFFFFFFFF
    x ^= x >> 7
    x ^= (x << 17) & 0xFFFFFFFFFFFFFFFF
    _s = x
    return x


def big(limbs):
    """limbs 個の 64 ビットの値をつなげた、巨大な整数（符号は、乱数）。0 のこともある。"""
    n = 0
    for _ in range(limbs):
        n = (n << 64) | rnd64()
    return -n if rnd64() & 1 else n


def pick():
    """大きさを、片寄らせて選ぶ（0、1、2 limb、境界の前後、数十 limb）。"""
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


# 63 ビットと 64 ビットの境界
for k in (61, 62, 63, 64, 65):
    for d in (-1, 0, 1):
        v = (1 << k) + d
        print(k, d, v, -v, v + 1, v - 1, v * 2, v * v, v // 3, v % 1000)

# 階乗
f = 1
for i in range(1, 60):
    f *= i
    if i % 10 == 0:
        print(i, f)

# フィボナッチ（100 項、500 項の下位の桁）
a, b = 0, 1
for i in range(500):
    a, b = b, a + b
    if i in (50, 92, 93, 94, 100, 200, 499):
        print(i, a)

# 累積の乗算と加算
x = 1
y = 3
for i in range(80):
    x = x * 7 + i
    y += y
print(x, y)
print(sum(range(10 ** 6)) * 10 ** 12, sum(i * i for i in range(10 ** 5)), sum([2 ** 62] * 10))
print(max(2 ** 100, 2 ** 99), min(-(2 ** 100), 0), abs(-(2 ** 100)), [2 ** 64 * i for i in range(4)])
print(sorted([2 ** 70, -(2 ** 70), 5, 2 ** 64, -3]), 2 ** 64 in {2 ** 64}, {2 ** 64: 1}[2 ** 64])
