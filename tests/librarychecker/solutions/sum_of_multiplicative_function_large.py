# competitive-verifier: PROBLEM https://judge.yosupo.jp/problem/sum_of_multiplicative_function_large
import sys

sys.setrecursionlimit(10000)
MOD = 469762049

data = sys.stdin.buffer.read().split()
t = int(data[0])

LIMIT = 3300000
sieve = [True] * (LIMIT + 1)
primes = []
for i in range(2, LIMIT + 1):
    if sieve[i]:
        primes.append(i)
        for j in range(i * i, LIMIT + 1, i):
            sieve[j] = False


def tri(v):
    # 2 から v までの整数の和を、MOD で割った余り
    a = v
    b = v + 1
    if a % 2 == 0:
        a //= 2
    else:
        b //= 2
    return (a % MOD) * (b % MOD) % MOD - 1


out = []
pos = 1
for _ in range(t):
    n = int(data[pos])
    ca = int(data[pos + 1])
    cb = int(data[pos + 2])
    pos += 3
    sq = 1
    while (sq + 1) * (sq + 1) <= n:
        sq += 1
    # 素数の個数と、素数の和を、n // i の値すべてで求める（Lucy_Hedgehog 法）
    c_lo = [0] * (sq + 2)
    s_lo = [0] * (sq + 2)
    c_hi = [0] * (sq + 2)
    s_hi = [0] * (sq + 2)
    for v in range(1, sq + 1):
        c_lo[v] = v - 1
        s_lo[v] = tri(v)
        w = n // v
        c_hi[v] = w - 1  # 個数は、正確な値（法で割らない）
        s_hi[v] = tri(w)
    for p in primes:
        if p * p > n:
            break
        cp = c_lo[p - 1]
        sp = s_lo[p - 1]
        p2 = p * p
        lim = n // p2
        if lim > sq:
            lim = sq
        for i in range(1, lim + 1):
            d = i * p
            if d <= sq:
                cv = c_hi[d]
                sv = s_hi[d]
            else:
                idx = n // d
                cv = c_lo[idx]
                sv = s_lo[idx]
            c_hi[i] -= cv - cp
            s_hi[i] = (s_hi[i] - (sv - sp) * p) % MOD
        # v // p が同じ値 q の v は、まとめて処理する（割り算を減らす）。大きい v から、小さい v へ
        q = sq // p
        while q * p >= p2 or q * p + p - 1 >= p2:
            lo_v = q * p
            if lo_v < p2:
                lo_v = p2
            hi_v = q * p + p - 1
            if hi_v > sq:
                hi_v = sq
            dc = c_lo[q] - cp
            ds = (s_lo[q] - sp) * p
            for v in range(hi_v, lo_v - 1, -1):
                c_lo[v] -= dc
                s_lo[v] = (s_lo[v] - ds) % MOD
            q -= 1
            if q < 0:
                break

    # 素数の個数 π と、素数の和 S から、素数での f の和 G(v) = a π(v) + b S(v) の表
    g_lo = [0] * (sq + 2)
    g_hi = [0] * (sq + 2)
    for v in range(1, sq + 1):
        g_lo[v] = (ca * (c_lo[v] % MOD) + cb * s_lo[v]) % MOD
        g_hi[v] = (ca * (c_hi[v] % MOD) + cb * s_hi[v]) % MOD

    def big_g(v):
        if v <= sq:
            return g_lo[v]
        return g_hi[n // v]

    ans = [(big_g(n) + 1) % MOD]  # 1 と、すべての素数

    def dfs(i, c, prod, cur):
        # prod は、primes[i] の c 乗を最大の素因数にもつ数。cur は、prod の手前の素数の冪での f の積
        p = primes[i]
        total = cur * ((ca * (c + 1) + cb * p) % MOD) % MOD
        lim = n // prod
        if lim >= p * p:
            dfs(i, c + 1, p * prod, cur)
        cur = cur * ((ca * c + cb * p) % MOD) % MOD
        total = (total + cur * (big_g(lim) - g_lo[p])) % MOD
        j = i + 1
        # p_j の 3 乗が lim 以下のものは、さらに掘り下げる
        while j < len(primes) and primes[j] * primes[j] <= lim // primes[j]:
            dfs(j, 1, prod * primes[j], cur)
            j += 1
        # p_j の 2 乗が lim 以下で、3 乗が lim より大きいものは、ここで一括して足す
        while j < len(primes) and primes[j] * primes[j] <= lim:
            q = primes[j]
            sm = (ca * 2 + cb * q) % MOD
            sm += (ca + cb * q) % MOD * (big_g(lim // q) - g_lo[q])
            total = (total + cur * (sm % MOD)) % MOD
            j += 1
        ans[0] = (ans[0] + total) % MOD

    i = 0
    while i < len(primes) and primes[i] * primes[i] <= n:
        dfs(i, 1, primes[i], 1)
        i += 1
    out.append(ans[0] % MOD)
print("\n".join(map(str, out)))
