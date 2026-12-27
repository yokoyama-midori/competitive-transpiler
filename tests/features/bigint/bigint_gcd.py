# Transpiler option: --bigint
# math.gcd and math.lcm: 0, negative numbers, values near 2^62,
# near 2^63 (absolute value of the minimum), 2^64, huge integers,
# and three or more arguments.
import math

_s = 2463534242


def rnd():
    global _s
    x = _s
    x ^= (x << 13) & 0xFFFFFFFF
    x ^= x >> 17
    x ^= (x << 5) & 0xFFFFFFFF
    _s = x
    return x


vals = [0, 1, -1, 2, -2, 6, -6, 12, 1 << 20, (1 << 62) - 1, 1 << 62, -(1 << 62), (1 << 63) - 1, 1 << 63, -(1 << 63),
        (1 << 64) - 1, 1 << 64, 3 ** 40, -(3 ** 40), (1 << 100), -(1 << 100) + 7, 10 ** 30]
vals += [((rnd() << 32) | rnd()) * (1 if rnd() % 2 else -1) for _ in range(12)]
vals += [((rnd() << 64) | (rnd() << 32) | rnd()) for _ in range(6)]

acc = 0
for a in vals:
    for b in vals:
        g = math.gcd(a, b)
        assert g >= 0
        if g:
            assert a % g == 0 and b % g == 0
        acc = (acc * 1000003 + g) % 1000000007
        l = math.lcm(a, b)
        acc = (acc * 1000003 + l) % 1000000007
    print(a % 1000, math.gcd(a, 12), math.gcd(a, 1 << 40), math.gcd(a, 3 ** 20), math.lcm(a, 6))
print(acc)

# Large pairs with a common factor
p = 2305843009213693951
q = 1000000007
for k in (1, 2, 5):
    x = p * q * k
    y = p * 998244353 * (k + 1)
    print(math.gcd(x, y), math.gcd(x, -y), math.lcm(x, y) % 1000000007)
print(math.gcd(), math.gcd(7), math.gcd(12, 18, 24), math.gcd(2 ** 70, 2 ** 65, 6 * 2 ** 66), math.lcm(4, 6, 10))
