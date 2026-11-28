# competitive-verifier: PROBLEM https://judge.yosupo.jp/problem/sqrt_mod
import sys

input = sys.stdin.readline


def sqrt_mod(y, p):
    # Tonelli-Shanks 法。解がなければ -1
    y %= p
    if y == 0:
        return 0
    if p == 2:
        return y
    if pow(y, (p - 1) // 2, p) != 1:
        return -1
    q = p - 1
    s = 0
    while q % 2 == 0:
        q //= 2
        s += 1
    z = 2
    while pow(z, (p - 1) // 2, p) != p - 1:
        z += 1
    m = s
    c = pow(z, q, p)
    t = pow(y, q, p)
    r = pow(y, (q + 1) // 2, p)
    while t != 1:
        i = 0
        tt = t
        while tt != 1:
            tt = tt * tt % p
            i += 1
        b = c
        for _ in range(m - i - 1):
            b = b * b % p
        m = i
        c = b * b % p
        t = t * c % p
        r = r * b % p
    return r


t = int(input())
out = []
for _ in range(t):
    y, p = map(int, input().split())
    out.append(sqrt_mod(y, p))
print("\n".join(map(str, out)))
