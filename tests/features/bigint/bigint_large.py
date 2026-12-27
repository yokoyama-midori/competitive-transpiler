# Transpiler option: --bigint
# Very large integers (tens of thousands to hundreds of
# thousands of digits): multiplication, division, and conversion
# to and from decimal and hexadecimal strings. Generated with a
# deterministic random generator.
import sys

sys.set_int_max_str_digits(0)

_s = 2463534242


def rnd32():
    """Deterministic random generator (xorshift32)."""
    global _s
    x = _s
    x ^= (x << 13) & 0xFFFFFFFF
    x ^= x >> 17
    x ^= (x << 5) & 0xFFFFFFFF
    _s = x
    return x


def digits(n, alphabet):
    """A string of n digits (the first digit is not zero)."""
    out = [alphabet[1 + rnd32() % (len(alphabet) - 1)]]
    for _ in range(n - 1):
        out.append(alphabet[rnd32() % len(alphabet)])
    return "".join(out)


DEC = "0123456789"
HEX = "0123456789abcdef"

# Round trips through decimal strings (vary the digit count to
# exercise the divide-and-conquer path)
for n in (300, 1000, 5000, 12000, 25000):
    s = digits(n, DEC)
    x = int(s)
    assert str(x) == s
    print(n, x.bit_length(), x % 1000000007, str(-x)[:12], len(str(x * x)))

# Round trips through hexadecimal strings
for n in (100, 3000, 15000):
    h = digits(n, HEX)
    x = int(h, 16)
    assert format(x, "x") == h
    print(n, x.bit_length(), x % 998244353, hex(x)[:14], bin(x)[-8:])

# Multiplication (NTT path): pairs with different digit counts,
# equal pairs, and squaring.
a = int(digits(15000, DEC))
b = int(digits(12000, DEC))
c = int(digits(2500, DEC))
print((a * b) % 1000000007, (a * a) % 998244353, (a * c) % 1000000009, len(str(a * b)))
assert (a * b) * c == a * (b * c)
assert (a + b) * (a - b) == a * a - b * b

# Division (Newton's method path): quotient and remainder
# satisfy the division equation.
for na, nb in ((30000, 12000), (20000, 10000), (25000, 1500), (15000, 14000)):
    x = int(digits(na, DEC))
    y = int(digits(nb, DEC))
    q, r = divmod(x, y)
    assert q * y + r == x and 0 <= r < y
    print(na, nb, q % 1000000007, r % 998244353, len(str(q)))
    q2, r2 = divmod(-x, y)
    assert q2 * y + r2 == -x and 0 <= r2 < y
    print(q2 % 1000000007, r2 % 998244353)

# Huge powers of two and nearby values (digit-count boundaries)
p = 1 << 50000
print(len(str(p)), (p - 1) % 1000000007, len(str(p * p - 1)), str(p)[:20], str(p - 1)[-10:])
print((10 ** 15000 - 1) // 9 % 1000000007, len(str(10 ** 15000)), str(10 ** 15000 - 1)[:5])
