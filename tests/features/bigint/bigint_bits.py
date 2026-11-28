# 期待する失敗: 変換エラー
# 変換のオプション: --int-overflow=promote
# 多倍長整数のシフトとビット演算（<<、>>、&、|、^、~、bit_length、bit_count）。負の数は、2 の補数の無限桁として扱う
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
