# competitive-verifier: PROBLEM https://judge.yosupo.jp/problem/sqrt_of_formal_power_series_sparse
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



MOD = 998244353

n, k = map(int, input().split())
terms = []
for _ in range(k):
    i, a = map(int, input().split())
    terms.append((i, a))
terms.sort()
if not terms:
    print(*([0] * n))
else:
    shift = terms[0][0]
    if shift % 2 == 1:
        print(-1)
    else:
        h0 = terms[0][1]
        r0 = sqrt_mod(h0, MOD)
        if r0 == -1:
            print(-1)
        else:
            half = shift // 2
            length = n - half
            rest = [(i - shift, a) for i, a in terms[1:]]
            inv = [0, 1] + [0] * max(0, length - 1)
            for i in range(2, length + 1):
                inv[i] = (MOD - MOD // i) * inv[MOD % i] % MOD
            inv_h0 = pow(h0, MOD - 2, MOD)
            m = (MOD + 1) // 2
            b = [0] * length
            b[0] = r0
            # g = h^(1/2) のとき h g' = (1/2) h' g。b_i = (1 / (i h0)) sum_{j >= 1} (m j - (i - j)) h_j b_(i-j)
            for i in range(1, length):
                s = 0
                for j, a in rest:
                    if j > i:
                        break
                    s += (m * j - (i - j)) % MOD * a % MOD * b[i - j] % MOD
                b[i] = s % MOD * inv[i] % MOD * inv_h0 % MOD
            print(*([0] * half + b[:length]))
