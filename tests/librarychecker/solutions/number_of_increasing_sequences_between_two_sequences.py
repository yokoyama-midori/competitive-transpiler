# competitive-verifier: PROBLEM https://judge.yosupo.jp/problem/number_of_increasing_sequences_between_two_sequences
import sys

MOD = 998244353

roots_fwd = [[] for _ in range(26)]
roots_inv = [[] for _ in range(26)]


def get_roots(level, invert):
    table = roots_inv[level] if invert else roots_fwd[level]
    if len(table) == 0:
        length = 1 << level
        w = pow(3, (MOD - 1) // length, MOD)
        if invert:
            w = pow(w, MOD - 2, MOD)
        half = length // 2
        table = [1] * half
        for k in range(1, half):
            table[k] = table[k - 1] * w % MOD
        if invert:
            roots_inv[level] = table
        else:
            roots_fwd[level] = table
    return table


def ntt(a, invert):
    n = len(a)
    j = 0
    for i in range(1, n):
        bit = n >> 1
        while j & bit:
            j ^= bit
            bit >>= 1
        j ^= bit
        if i < j:
            a[i], a[j] = a[j], a[i]
    length = 2
    level = 1
    while length <= n:
        ws = get_roots(level, invert)
        half = length // 2
        for i in range(0, n, length):
            for k in range(half):
                u = a[i + k]
                v = a[i + k + half] * ws[k] % MOD
                x = u + v
                if x >= MOD:
                    x -= MOD
                y = u - v
                if y < 0:
                    y += MOD
                a[i + k] = x
                a[i + k + half] = y
        length *= 2
        level += 1
    if invert:
        inv_n = pow(n, MOD - 2, MOD)
        for i in range(n):
            a[i] = a[i] * inv_n % MOD


def convolve_full(a, b):
    # a * b（長さは、len(a) + len(b) - 1）
    need = len(a) + len(b) - 1
    size = 1
    while size < need:
        size *= 2
    fa = a + [0] * (size - len(a))
    fb = b + [0] * (size - len(b))
    ntt(fa, False)
    ntt(fb, False)
    for i in range(size):
        fa[i] = fa[i] * fb[i] % MOD
    ntt(fa, True)
    return fa[:need]




def convolve(a, b):
    if len(a) == 0 or len(b) == 0:
        return []
    if min(len(a), len(b)) <= 60:
        res = [0] * (len(a) + len(b) - 1)
        for i in range(len(a)):
            x = a[i]
            if x == 0:
                continue
            for j in range(len(b)):
                res[i + j] = (res[i + j] + x * b[j]) % MOD
        return res
    return convolve_full(a, b)


import bisect

sys.setrecursionlimit(10000)

data = sys.stdin.buffer.read().split()
n = int(data[0])
m_val = int(data[1])
a = [int(data[2 + i]) for i in range(n)]
b = [int(data[2 + n + i]) - 1 for i in range(n)]

# 条件: 広義単調増加な整数列 x で、a[i] <= x[i] <= b[i]（a, b の単調性は、この下で直す）
impossible = False
for i in range(n):
    if a[i] > b[i]:
        impossible = True
    if i > 0 and b[i] < a[i - 1]:
        impossible = True
for i in range(n - 2, -1, -1):
    b[i] = min(b[i], b[i + 1])
for i in range(1, n):
    a[i] = max(a[i], a[i - 1])
a_last = a[n - 1]
b_last = b[n - 1]
for i in range(n - 1, 0, -1):
    a[i] = min(a[i], a[i - 1])
shift = a[0]
for i in range(n):
    a[i] -= shift
    b[i] -= shift
n += 1
a.append(a_last - shift)
b.append(b_last + 5 - shift)
for i in range(n):
    if a[i] > b[i]:
        impossible = True
    if i > 0 and b[i] < a[i - 1]:
        impossible = True

table_size = max((n + max(a[n - 1], b[n - 1])) * 2 + 10, 100)
fac = [1] * table_size
inv = [1] * table_size
finv = [1] * table_size
for i in range(2, table_size):
    fac[i] = fac[i - 1] * i % MOD
    inv[i] = (MOD - inv[MOD % i] * (MOD // i) % MOD) % MOD
    finv[i] = finv[i - 1] * inv[i] % MOD


def enumerate_f(length, v, count):
    # f(x) = Σ_i C(length - 1 - i + x, x) v[i] の、x = 0 .. count - 1 での値
    w = v[:length][::-1]
    for i in range(length):
        w[i] = w[i] * finv[i] % MOD
    w.reverse()
    fsub = [fac[i] for i in range(length + count)]
    f = convolve(w, fsub)
    return [f[length - 1 + i] * finv[i] % MOD for i in range(count)]


def enumerate_g(length, v, l):
    # g(x) = Σ_i C(l - i + x, l) v[i] の、x = 0 .. length - 1 での値
    gsub = [0] * (length - 1) + [fac[l + i] * finv[i] % MOD for i in range(length)]
    g = convolve(v[:length], gsub)
    return [g[length - 1 + i] * finv[l] % MOD for i in range(length)]


def sub(length, heights, start):
    # 横の長さ length の格子。左から i 番目の地点から、heights[i] だけ上に伸びる辺がある（heights は、広義単調増加）。
    # 下辺の左から i 番目の地点に、start[i] が書かれている。この状態で、格子点を数える動的計画法をしたときの、
    # 一番右の辺（長さ heights[length - 1] + 1）に書かれる値を返す
    top = heights[length - 1]
    res = [0] * (top + 1)
    if length == 1:
        for i in range(top + 1):
            res[i] = start[0]
        return res
    if length == 2:
        for i in range(top + 1):
            res[i] = (start[0] * min(i + 1, heights[0] + 1) + start[1]) % MOD
        return res
    mid = length // 2
    front_top = heights[mid]
    heights_front = heights[: mid + 1]
    start_front = start[: mid + 1]
    start_front[mid] = 0
    heights_back = [heights[i] - front_top for i in range(mid, length)]
    start_end = start[mid:length]
    sub_front = sub(mid + 1, heights_front, start_front)
    for i in range(front_top, 0, -1):
        sub_front[i] = (sub_front[i] - sub_front[i - 1]) % MOD
    back_len = length - mid
    sub_front_f = enumerate_f(front_top + 1, sub_front, back_len)
    sub_front_g = enumerate_g(front_top + 1, sub_front, back_len - 1)
    start_end_f = enumerate_f(back_len, start_end, front_top + 1)
    start_end_g = enumerate_g(back_len, start_end, front_top)
    for i in range(front_top):
        res[i] = (sub_front_g[i] + start_end_f[i]) % MOD
    for i in range(back_len):
        start_end[i] = (sub_front_f[i] + start_end_g[i]) % MOD
    for i in range(back_len - 1, 0, -1):
        start_end[i] = (start_end[i] - start_end[i - 1]) % MOD
    sub_end = sub(back_len, heights_back, start_end)
    for i in range(len(sub_end)):
        res[i + front_top] = sub_end[i]
    return res


def count_sequences():
    if impossible:
        return 0
    if n == 1:
        return (b[0] - a[0] + 1) % MOD
    dist = bisect.bisect_right(a, a[0])
    px = 0
    py = a[0]
    qx = dist - 1
    qy = a[0]
    if qx == 0:
        qy = b[0]
    now = [0] * (abs(qx - px) + abs(qy - py) + 1)
    now[0] = 1
    while qx != n - 1 or qy != b[n - 1]:
        size = len(now)
        for i in range(size - 1, 0, -1):
            if i == 1 and px == 0 and py == 0:
                break
            now[i] = (now[i] - now[i - 1]) % MOD
        if py == qy:
            # 上に伸ばす
            heights = [b[px + i] - py for i in range(qx - px + 1)]
            now = sub(qx - px + 1, heights, now)
            px = qx
            py = qy
            qy = b[qx]
        else:
            # 右に伸ばす
            index = bisect.bisect_right(a, qy)
            heights = [bisect.bisect_right(a, py + i) - px for i in range(qy - py + 1)]
            base = heights[0]
            for i in range(qy - py, -1, -1):
                heights[i] -= base
            now = sub(qy - py + 1, heights, now)
            px = qx
            py = qy
            qx = index - 1
    return now[len(now) - 1] % MOD


print(count_sequences())
