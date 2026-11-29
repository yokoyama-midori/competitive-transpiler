# competitive-verifier: PROBLEM https://judge.yosupo.jp/problem/nim_product_64
# Transpiler option: --int-overflow=promote
import sys

input = sys.stdin.readline

# Products of byte-sized values fit in a compact lookup table.
byte_products = bytearray(256 * 256)
byte_products_ready = False
field_order = 65535
logs = [0] * (field_order + 1)
powers = [0] * (2 * field_order)


def build_product(a, b, k):
    if k == 3 and byte_products_ready:
        return byte_products[(a << 8) | b]
    # Split each element into two halves using the quadratic field extension.
    if a < 2 or b < 2:
        return a * b
    h = 1 << (k - 1)
    mask = (1 << h) - 1
    a1 = a >> h
    a0 = a & mask
    b1 = b >> h
    b0 = b & mask
    c11 = build_product(a1, b1, k - 1)
    c00 = build_product(a0, b0, k - 1)
    c01 = build_product(a0 ^ a1, b0 ^ b1, k - 1)
    hi = c01 ^ c00
    lo = c00 ^ build_product(c11, 1 << (h - 1), k - 1)
    return (hi << h) | lo


for x in range(256):
    for y in range(x + 1):
        product = build_product(x, y, 3)
        byte_products[(x << 8) | y] = product
        byte_products[(y << 8) | x] = product
byte_products_ready = True

def field_power(base, exponent):
    result = 1
    while exponent > 0:
        if exponent & 1:
            result = build_product(result, base, 4)
        base = build_product(base, base, 4)
        exponent >>= 1
    return result


# Nonzero elements of the 16-bit field form a cyclic group.
for generator in range(2, field_order + 1):
    if all(field_power(generator, field_order // p) != 1 for p in (3, 5, 17, 257)):
        break
value = 1
for exponent in range(field_order):
    logs[value] = exponent
    powers[exponent] = value
    powers[exponent + field_order] = value
    value = build_product(value, generator, 4)
def multiply16(a, b):
    if a == 0 or b == 0:
        return 0
    return powers[logs[a] + logs[b]]


def fixed_product_table(multiplier, level, shift):
    basis = [build_product(1 << (i + shift), multiplier, level) for i in range(16)]
    table = [0] * 65536
    for x in range(1, 65536):
        low_bit = x & -x
        table[x] = table[x ^ low_bit] ^ basis[low_bit.bit_length() - 1]
    return table


correction16 = fixed_product_table(1 << 15, 4, 0)
correction32_low = fixed_product_table(1 << 31, 5, 0)
correction32_high = fixed_product_table(1 << 31, 5, 16)


def multiply32(a, b):
    a_low = a & 65535
    a_high = a >> 16
    b_low = b & 65535
    b_high = b >> 16
    low = multiply16(a_low, b_low)
    high = multiply16(a_high, b_high)
    combined = multiply16(a_low ^ a_high, b_low ^ b_high)
    return ((combined ^ low) << 16) | (low ^ correction16[high])


def multiply64(a, b):
    a_low = a & 4294967295
    a_high = a >> 32
    b_low = b & 4294967295
    b_high = b >> 32
    low = multiply32(a_low, b_low)
    high = multiply32(a_high, b_high)
    combined = multiply32(a_low ^ a_high, b_low ^ b_high)
    correction = correction32_low[high & 65535] ^ correction32_high[high >> 16]
    return ((combined ^ low) << 32) | (low ^ correction)


t = int(input())
out = []
for _ in range(t):
    a, b = map(int, input().split())
    out.append(multiply64(a, b))
print("\n".join(map(str, out)))
