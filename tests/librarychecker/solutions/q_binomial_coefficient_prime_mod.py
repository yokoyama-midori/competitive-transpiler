# competitive-verifier: PROBLEM https://judge.yosupo.jp/problem/q_binomial_coefficient_prime_mod
import sys

data = sys.stdin.buffer.read().split()
t = int(data[0])
m = int(data[1])
q = int(data[2])
ns = [0] * t
ks = [0] * t
nmax = 0
for i in range(t):
    ns[i] = int(data[3 + 2 * i])
    ks[i] = int(data[4 + 2 * i])
    if ns[i] > nmax:
        nmax = ns[i]

# q の位数 d（q^d ≡ 1 となる最小の d）。nmax より大きければ、その先は使わない
d = nmax + 1
if q != 0:
    cur = q % m
    j = 1
    while j <= nmax:
        if cur == 1 % m:
            d = j
            break
        cur = cur * q % m
        j += 1
limit = min(d - 1, nmax)  # q 階乗の表は、limit まで

# F[i] = Π_{j=1..i} (1 - q^j)。d 未満では、どれも 0 にならない
F = [1] * (limit + 1)
qp = 1
for i in range(1, limit + 1):
    qp = qp * q % m
    F[i] = F[i - 1] * ((1 - qp) % m) % m
invF = [1] * (limit + 1)
invF[limit] = pow(F[limit], m - 2, m)
qp_list_needed = limit
# invF[i-1] = invF[i] * (1 - q^i)。q^i を、後ろから求め直す
qpow = pow(q, limit, m)
qinv = pow(q, m - 2, m) if q % m != 0 else 0
for i in range(limit, 0, -1):
    invF[i - 1] = invF[i] * ((1 - qpow) % m) % m
    if q % m != 0:
        qpow = qpow * qinv % m
    else:
        qpow = 0

# 通常の二項係数（n // d、k // d の部分）。n // d は nmax // d 以下
top = nmax // d
fact = [1] * (top + 1)
for i in range(1, top + 1):
    fact[i] = fact[i - 1] * i % m
ifact = [1] * (top + 1)
ifact[top] = pow(fact[top], m - 2, m)
for i in range(top, 0, -1):
    ifact[i - 1] = ifact[i] * i % m

out = []
for i in range(t):
    n = ns[i]
    k = ks[i]
    if k > n:
        out.append(0)
        continue
    hi_n = n // d
    hi_k = k // d
    lo_n = n % d
    lo_k = k % d
    if hi_k > hi_n or lo_k > lo_n:
        out.append(0)
        continue
    res = fact[hi_n] * ifact[hi_k] % m * ifact[hi_n - hi_k] % m
    res = res * F[lo_n] % m * invF[lo_k] % m * invF[lo_n - lo_k] % m
    out.append(res)
print("\n".join(map(str, out)))
