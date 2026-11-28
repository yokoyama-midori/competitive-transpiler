# competitive-verifier: PROBLEM https://judge.yosupo.jp/problem/dirichlet_convolution_and_prefix_sums
import math
import sys

MOD = 998244353

# 数列 f, g の、Q_N = { floor(N / x) } の各値までの累積和から、ディリクレ畳み込み h = f * g の、同じ値までの累積和を求める。
# 累積和の添字: id <= SQ なら値 id、そうでなければ値 N // (sz - id)。
# 累積和の「差分」が 0 でない場所（x の候補、y の候補）だけを使って、長方形ごとに、z = x * y の範囲へ、差分配列で加える。


def solve_case(n, f_prefix, g_prefix):
    root = math.isqrt(n)
    while root * root + root <= n:
        root += 1
    m = n // root
    values = []
    for i in range(1, m + 1):
        values.append(n // (n // (i + 1) + 1))
    for i in range(root - 1, 0, -1):
        values.append(n // i)
    sq = math.isqrt(n)
    sz = sq + n // (sq + 1) + 1

    def index_of(x):
        if x <= sq:
            return x
        return sz - n // x

    def to_cumulative(prefix):
        diff = prefix[:]
        for i in range(len(values) - 2, -1, -1):
            diff[i + 1] = (diff[i + 1] - diff[i]) % MOD
        dat = [0] * sz
        for i in range(len(values)):
            dat[index_of(values[i])] = diff[i]
        for i in range(sz - 1):
            dat[i + 1] = (dat[i + 1] + dat[i]) % MOD
        return dat

    a = to_cumulative(f_prefix)
    b = to_cumulative(g_prefix)
    c = [0] * (sz + 1)
    x_exist = [i for i in range(2, sz) if a[i] != a[i - 1]]
    y_exist = [i for i in range(2, sz) if b[i] != b[i - 1]]

    def add_rect(x1, x2, y1, y2, z1, z2):
        add = (a[x2] - a[x1 - 1]) * (b[y2] - b[y1 - 1]) % MOD
        c[z1] = (c[z1] + add) % MOD
        c[z2 + 1] = (c[z2 + 1] - add) % MOD

    add_rect(1, 1, 1, 1, 1, sz - 1)
    for k in range(2, sz):
        z = sz - k
        idx_z = index_of(z)
        for x in x_exist:
            y_lo = max(index_of(x), idx_z) + 1
            y_hi = index_of(n // x // z)
            if y_hi < y_lo:
                break
            add_rect(x, x, y_lo, y_hi, k, k)
        for y in y_exist:
            y_lo = max(index_of(y), idx_z) + 1
            y_hi = index_of(n // y // z)
            if y_hi < y_lo:
                break
            add_rect(y_lo, y_hi, y, y, k, k)
        add_rect(1, 1, k, k, k, sz - 1)
        add_rect(k, k, 1, 1, k, sz - 1)
        z_hi = index_of(n // k)
        for y in y_exist:
            if y >= k:
                break
            z_lo = index_of(k * y)
            if z_hi < z_lo:
                break
            add_rect(k, k, y, y, z_lo, z_hi)
        for x in x_exist:
            if x >= k:
                break
            z_lo = index_of(k * x)
            if z_hi < z_lo:
                break
            add_rect(x, x, k, k, z_lo, z_hi)
        z_lo = index_of(k * k)
        if z_lo < sz:
            add_rect(k, k, k, k, z_lo, sz - 1)
    result = c[:sz]
    for i in range(sz - 1):
        result[i + 1] = (result[i + 1] + result[i]) % MOD
    return [result[index_of(v)] for v in values]


data = sys.stdin.buffer.read().split()
t = int(data[0])
pos = 1
out = []
for _ in range(t):
    n = int(data[pos])
    pos += 1
    root = math.isqrt(n)
    while root * root + root <= n:
        root += 1
    count = n // root + root - 1
    f_prefix = [int(data[pos + i]) for i in range(count)]
    pos += count
    g_prefix = [int(data[pos + i]) for i in range(count)]
    pos += count
    out.append(" ".join(map(str, solve_case(n, f_prefix, g_prefix))))
print("\n".join(out))
