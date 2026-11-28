# competitive-verifier: PROBLEM https://judge.yosupo.jp/problem/stirling_number_of_the_second_kind_small_p_large_n
import sys

data = sys.stdin.buffer.read().split()
t = int(data[0])
p = int(data[1])

# 階乗（p 未満）と、ルーカスの定理による二項係数
fact = [1] * p
for i in range(1, p):
    fact[i] = fact[i - 1] * i % p
ifact = [1] * p
ifact[p - 1] = pow(fact[p - 1], p - 2, p)
for i in range(p - 1, 0, -1):
    ifact[i - 1] = ifact[i] * i % p


def binom(n, k):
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


# S2[m][b]（1 <= m <= p - 1）を、三角形の形で、平らに並べる。行 m の先頭は m * (m + 1) // 2
tri = [0] * (p * (p + 1) // 2 + 1)
tri[0] = 1  # S(0, 0)
for m in range(1, p):
    base = m * (m + 1) // 2
    prev = (m - 1) * m // 2
    for b in range(0, m + 1):
        v = 0
        if b >= 1:
            v = tri[prev + b - 1]
        if b <= m - 1:
            v += b * tri[prev + b]
        tri[base + b] = v % p

out = []
for i in range(t):
    n = int(data[2 + 2 * i])
    k = int(data[3 + 2 * i])
    a = k // p
    b = k % p
    nn = n - a * p
    if a == 0:
        if n == 0:
            out.append(1 if b == 0 else 0)
        else:
            r = (n - 1) % (p - 1) + 1
            if b > r:
                out.append(0)
            else:
                out.append(tri[r * (r + 1) // 2 + b])
        continue
    j = nn // (p - 1)
    rho = nn % (p - 1)
    if rho >= 1:
        s = 0
        if b <= rho:
            s = tri[rho * (rho + 1) // 2 + b]
        out.append(binom(a + j, j) * s % p)
    else:
        r = p - 1
        s = 0
        if b <= r:
            s = tri[r * (r + 1) // 2 + b]
        res = 0
        if j >= 1:
            res = binom(a + j - 1, j - 1) * s % p
        if b == 0:
            res = (res + binom(a - 1 + j, j)) % p
        out.append(res)
print("\n".join(map(str, out)))
