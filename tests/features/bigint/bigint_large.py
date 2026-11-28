# 変換のオプション: --int-overflow=promote
# 非常に大きい整数（数万〜数十万桁）の、乗算、除算、10 進と 16 進の文字列との変換。決定的な乱数で作る
import sys

sys.set_int_max_str_digits(0)

_s = 2463534242


def rnd32():
    """決定的な乱数（xorshift32）"""
    global _s
    x = _s
    x ^= (x << 13) & 0xFFFFFFFF
    x ^= x >> 17
    x ^= (x << 5) & 0xFFFFFFFF
    _s = x
    return x


def digits(n, alphabet):
    """n 桁の数字列（先頭は 0 でない）"""
    out = [alphabet[1 + rnd32() % (len(alphabet) - 1)]]
    for _ in range(n - 1):
        out.append(alphabet[rnd32() % len(alphabet)])
    return "".join(out)


DEC = "0123456789"
HEX = "0123456789abcdef"

# 10 進の文字列との往復（桁数を変えて、分割統治の経路を通す）
for n in (300, 1000, 5000, 12000, 25000):
    s = digits(n, DEC)
    x = int(s)
    assert str(x) == s
    print(n, x.bit_length(), x % 1000000007, str(-x)[:12], len(str(x * x)))

# 16 進の文字列との往復
for n in (100, 3000, 15000):
    h = digits(n, HEX)
    x = int(h, 16)
    assert format(x, "x") == h
    print(n, x.bit_length(), x % 998244353, hex(x)[:14], bin(x)[-8:])

# 乗算（NTT の経路）: 桁数が違う組と、等しい組、二乗
a = int(digits(15000, DEC))
b = int(digits(12000, DEC))
c = int(digits(2500, DEC))
print((a * b) % 1000000007, (a * a) % 998244353, (a * c) % 1000000009, len(str(a * b)))
assert (a * b) * c == a * (b * c)
assert (a + b) * (a - b) == a * a - b * b

# 除算（ニュートン法の経路）: 商と余りが、割った式を満たす
for na, nb in ((30000, 12000), (20000, 10000), (25000, 1500), (15000, 14000)):
    x = int(digits(na, DEC))
    y = int(digits(nb, DEC))
    q, r = divmod(x, y)
    assert q * y + r == x and 0 <= r < y
    print(na, nb, q % 1000000007, r % 998244353, len(str(q)))
    q2, r2 = divmod(-x, y)
    assert q2 * y + r2 == -x and 0 <= r2 < y
    print(q2 % 1000000007, r2 % 998244353)

# 巨大な 2 の累乗と、その近く（桁がそろう境界）
p = 1 << 50000
print(len(str(p)), (p - 1) % 1000000007, len(str(p * p - 1)), str(p)[:20], str(p - 1)[-10:])
print((10 ** 15000 - 1) // 9 % 1000000007, len(str(10 ** 15000)), str(10 ** 15000 - 1)[:5])
