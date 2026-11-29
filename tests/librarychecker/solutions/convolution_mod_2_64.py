# competitive-verifier: PROBLEM https://judge.yosupo.jp/problem/convolution_mod_2_64
# 変換のオプション: --int-overflow=promote
import sys

# Each prime supports transforms of length 2**20. Their product exceeds
# 2**147, the upper bound on a coefficient before reduction modulo 2**64.
MODULI = [(2013265921, 31), (1811939329, 13), (1224736769, 3),
          (998244353, 3), (469762049, 3)]
MASK64 = (1 << 64) - 1


def roots_for(size, mod, root):
    tables = [[1]]
    half = 2
    while half * 2 <= size:
        step = pow(root, (mod - 1) // (half * 2), mod)
        weights = [1] * half
        for k in range(1, half):
            weights[k] = weights[k - 1] * step % mod
        tables.append(weights)
        half *= 2
    return tables


def forward(values, mod, tables):
    # Output is in bit-reversed order, which the inverse consumes directly.
    n = len(values)
    half = n // 2
    level = len(tables) - 1
    while half:
        weights = tables[level]
        for start in range(0, n, half * 2):
            for k in range(half):
                i = start + k
                j = i + half
                x = values[i]
                y = values[j]
                s = x + y
                d = x - y
                values[i] = s - mod if s >= mod else s
                values[j] = (d + mod if d < 0 else d) * weights[k] % mod
        half //= 2
        level -= 1


def inverse(values, mod, tables, need):
    n = len(values)
    half = 1
    for weights in tables:
        if half >= n:
            break
        for start in range(0, n, half * 2):
            for k in range(half):
                i = start + k
                j = i + half
                x = values[i]
                y = values[j] * weights[k] % mod
                s = x + y
                d = x - y
                values[i] = s - mod if s >= mod else s
                values[j] = d + mod if d < 0 else d
        half *= 2
    scale = pow(n, mod - 2, mod)
    for i in range(need):
        values[i] = values[i] * scale % mod


def convolution(a, b):
    n, m = len(a), len(b)
    need = n + m - 1
    result = [0] * need
    if min(n, m) <= 16:
        for i in range(n):
            for j in range(m):
                result[i + j] = (result[i + j] + a[i] * b[j]) & MASK64
        return result

    size = 1
    while size < need:
        size *= 2
    product = 1
    for mod, root in MODULI:
        left = [value % mod for value in a] + [0] * (size - n)
        right = [value % mod for value in b] + [0] * (size - m)
        tables = roots_for(size, mod, root)
        forward(left, mod, tables)
        forward(right, mod, tables)
        for i in range(size):
            left[i] = left[i] * right[i] % mod
        inverse(left, mod, roots_for(size, mod, pow(root, mod - 2, mod)), need)
        if product == 1:
            result = left[:need]
        else:
            factor = pow(product % mod, mod - 2, mod)
            for i in range(need):
                digit = (left[i] - result[i] % mod) * factor % mod
                result[i] += product * digit
        product *= mod
    return [value & MASK64 for value in result]


data = sys.stdin.buffer.read().split()
n, m = int(data[0]), int(data[1])
a = [int(data[2 + i]) for i in range(n)]
b = [int(data[2 + n + i]) for i in range(m)]
print(*convolution(a, b))
