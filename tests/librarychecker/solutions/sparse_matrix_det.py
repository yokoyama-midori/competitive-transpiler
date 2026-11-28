# competitive-verifier: PROBLEM https://judge.yosupo.jp/problem/sparse_matrix_det
import sys

input = sys.stdin.readline

import random
import sys

MOD = 998244353

data = sys.stdin.buffer.read().split()
n = int(data[0])
k = int(data[1])
rows = [0] * k
cols = [0] * k
vals = [0] * k
for i in range(k):
    rows[i] = int(data[2 + 3 * i])
    cols[i] = int(data[3 + 3 * i])
    vals[i] = int(data[4 + 3 * i])


def berlekamp_massey(s):
    # s を生成する、最短の線形漸化式 s[i] = Σ c[j] s[i-1-j] の c を返す
    c = []
    b = []
    fail = 0
    last_delta = 1
    for i in range(len(s)):
        delta = s[i]
        for j in range(len(c)):
            delta = (delta - c[j] * s[i - 1 - j]) % MOD
        if delta == 0:
            continue
        if len(c) == 0:
            c = [0] * (i + 1)
            fail = i
            b = []
            last_delta = delta
            continue
        coef = delta * pow(last_delta, MOD - 2, MOD) % MOD
        new_c = [0] * (i - fail - 1) + [(-coef) % MOD] + [coef * x % MOD for x in b]
        # new_c = coef * x^(i-fail) * (1 - b) の形に、c を足す
        new_c = [0] * (i - fail - 1)
        new_c.append(coef)
        for x in b:
            new_c.append((-coef * x) % MOD)
        if len(new_c) < len(c):
            new_c = new_c + [0] * (len(c) - len(new_c))
        for j in range(len(c)):
            new_c[j] = (new_c[j] + c[j]) % MOD
        if i - fail + len(b) >= len(c):
            b = c
            fail = i
            last_delta = delta
        c = new_c
    return c


answer = -1
for attempt in range(12):
    d = [random.randint(1, MOD - 1) for _ in range(n)]
    # B = A · diag(d) の要素
    bv = [vals[i] * d[cols[i]] % MOD for i in range(k)]
    u = [random.randint(0, MOD - 1) for _ in range(n)]
    v = [random.randint(0, MOD - 1) for _ in range(n)]
    seq = [0] * (2 * n)
    cur = v[:]
    for t in range(2 * n):
        total = 0
        for i in range(n):
            total = (total + u[i] * cur[i]) % MOD
        seq[t] = total
        nxt = [0] * n
        for i in range(k):
            nxt[rows[i]] = (nxt[rows[i]] + bv[i] * cur[cols[i]]) % MOD
        cur = nxt
    c = berlekamp_massey(seq)
    deg = len(c)
    # 最小多項式は x^deg - c[0] x^(deg-1) - ... - c[deg-1]。定数項は -c[deg-1]
    if deg == 0:
        answer = 0
        break
    const = (-c[deg - 1]) % MOD
    if const == 0:
        answer = 0
        break
    if deg < n:
        continue
    det_b = const if n % 2 == 0 else (-const) % MOD
    prod = 1
    for x in d:
        prod = prod * x % MOD
    answer = det_b * pow(prod, MOD - 2, MOD) % MOD
    break
print(answer % MOD if answer >= 0 else 0)
