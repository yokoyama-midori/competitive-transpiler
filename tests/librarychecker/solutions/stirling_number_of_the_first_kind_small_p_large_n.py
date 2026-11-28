# competitive-verifier: PROBLEM https://judge.yosupo.jp/problem/stirling_number_of_the_first_kind_small_p_large_n
import sys

data = sys.stdin.buffer.read().split()
t = int(data[0])
p = int(data[1])

fact = [1] * p
for i in range(1, p):
    fact[i] = fact[i - 1] * i % p
ifact = [1] * p
ifact[p - 1] = pow(fact[p - 1], p - 2, p)
for i in range(p - 1, 0, -1):
    ifact[i - 1] = ifact[i] * i % p


def binom(n, k):
    # ルーカスの定理
    if k < 0 or k > n:
        return 0
    res = 1
    while n > 0 or k > 0:
        a = n % p
        b = k % p
        if b > a:
            return 0
        res = res * fact[a] % p * ifact[b] % p * ifact[a - b] % p
        n //= p
        k //= p
    return res


# 符号つき第 1 種スターリング数 s(b, t)（b < p）を、三角形の形で、平らに並べる
tri = [0] * (p * (p + 1) // 2 + 1)
tri[0] = 1
for b in range(1, p):
    base = b * (b + 1) // 2
    prev = (b - 1) * b // 2
    for u in range(0, b + 1):
        v = 0
        if u >= 1:
            v = tri[prev + u - 1]
        if u <= b - 1:
            v -= (b - 1) * tri[prev + u]
        tri[base + u] = v % p

out = []
for i in range(t):
    n = int(data[2 + 2 * i])
    k = int(data[3 + 2 * i])
    a = n // p
    b = n % p
    # (x^p - x)^a * (x)_b の x^k の係数。(x^p - x)^a = Σ_j C(a, j) (-1)^(a-j) x^((p-1) j + a)
    d = k - a
    if d < 0:
        out.append(0)
        continue
    # t = d - (p - 1) j が、0 以上 b 以下
    j_hi = d // (p - 1)
    lo_num = d - b
    j_lo = 0
    if lo_num > 0:
        j_lo = (lo_num + p - 2) // (p - 1)
    if j_hi > a:
        j_hi = a
    res = 0
    j = j_lo
    while j <= j_hi:
        tt = d - (p - 1) * j
        if tt >= 0 and tt <= b:
            term = binom(a, j) * tri[b * (b + 1) // 2 + tt] % p
            if (a - j) % 2 == 1:
                term = (p - term) % p
            res = (res + term) % p
        j += 1
    out.append(res)
print("\n".join(map(str, out)))
