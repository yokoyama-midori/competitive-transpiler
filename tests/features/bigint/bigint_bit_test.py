# Transpiler option: --bigint
# Check integer bit tests (x >> k) & 1 and &, |, ^ on small
# integers, huge integers, and negative numbers.
_s = 88172645463325252


def rnd64():
    """Deterministic random generator (xorshift64)."""
    global _s
    x = _s
    x ^= (x << 13) & 0xFFFFFFFFFFFFFFFF
    x ^= x >> 7
    x ^= (x << 17) & 0xFFFFFFFFFFFFFFFF
    _s = x
    return x


def big(limbs):
    n = 0
    for _ in range(limbs):
        n = (n << 64) | rnd64()
    return n


values = [0, 1, -1, 2, -2, 5, -5, 255, -256, (1 << 62) - 1, 1 << 62, -(1 << 62), -(1 << 62) - 1, (1 << 63) - 1,
          1 << 63, -(1 << 63), 1 << 64, -(1 << 64), (1 << 64) - 1, -(1 << 130), (1 << 130) + 12345]
for _ in range(12):
    v = big(1 + rnd64() % 6)
    values.append(v)
    values.append(-v)
    values.append(v << (rnd64() % 70))

for v in values:
    bits = []
    for k in (0, 1, 2, 31, 32, 33, 62, 63, 64, 65, 127, 128, 129, 200, 1000, 100000):
        bits.append((v >> k) & 1)
        assert (v >> k) & 1 == 1 & (v >> k)
    print(v.bit_length(), "".join(map(str, bits)))

# k is a variable; loop over all bits.
x = big(5) | 1
y = -x
n = x.bit_length() + 5
print(sum((x >> i) & 1 for i in range(n)), sum((y >> i) & 1 for i in range(n)), x.bit_count())

# Pairs of non-negative values, and pairs with opposite signs: &, |, ^
acc = 0
for a in values:
    for b in values:
        acc = (acc * 31 + (a & b) + 3 * (a | b) + 5 * (a ^ b)) % 1000000007
print(acc)
a = big(4)
b = big(2)
print(a & b == b & a, (a | b) - (a & b) == a ^ b, (a ^ b) ^ b == a)
