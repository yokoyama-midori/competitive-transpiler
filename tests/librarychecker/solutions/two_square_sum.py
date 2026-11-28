# competitive-verifier: PROBLEM https://judge.yosupo.jp/problem/two_square_sum
# 変換のオプション: --int-overflow=promote
import math
import random


def is_prime(n):
    if n < 2:
        return False
    for p in (2, 3, 5, 7, 11, 13, 17, 19, 23, 29, 31, 37):
        if n % p == 0:
            return n == p
    d = n - 1
    s = 0
    while d % 2 == 0:
        d //= 2
        s += 1
    for a in (2, 3, 5, 7, 11, 13, 17, 19, 23, 29, 31, 37):
        x = pow(a, d, n)
        if x == 1 or x == n - 1:
            continue
        for _ in range(s - 1):
            x = x * x % n
            if x == n - 1:
                break
        else:
            return False
    return True


def rho(n):
    if n % 2 == 0:
        return 2
    while True:
        c = random.randrange(1, n)
        x = y = random.randrange(0, n)
        d = 1
        while d == 1:
            x = (x * x + c) % n
            y = (y * y + c) % n
            y = (y * y + c) % n
            d = math.gcd(abs(x - y), n)
        if d != n:
            return d


def factor(n, out):
    if n == 1:
        return
    if is_prime(n):
        out.append(n)
        return
    d = rho(n)
    factor(d, out)
    factor(n // d, out)



def sqrt_minus_one(p):
    # p は、4 で割って 1 余る素数。x^2 ≡ -1 (mod p) の x を返す
    x = 1
    while True:
        x += 1
        r = pow(x, (p - 1) // 4, p)
        if r * r % p == p - 1:
            return r


def round_div(a, n):
    # a / n を、四捨五入した整数（n > 0）
    return (2 * a + n) // (2 * n)


def gaussian_mul(a, b):
    return (a[0] * b[0] - a[1] * b[1], a[0] * b[1] + a[1] * b[0])


def gaussian_mod(a, b):
    # ガウス整数の剰余（商は、最も近いガウス整数）
    n = b[0] * b[0] + b[1] * b[1]
    num = gaussian_mul(a, (b[0], -b[1]))
    q = (round_div(num[0], n), round_div(num[1], n))
    qb = gaussian_mul(q, b)
    return (a[0] - qb[0], a[1] - qb[1])


def gaussian_gcd(a, b):
    while b[0] != 0 or b[1] != 0:
        a, b = b, gaussian_mod(a, b)
    return a


def prime_norm(p):
    # p = x^2 + y^2 となる (x, y)
    if p == 2:
        return (1, 1)
    g = gaussian_gcd((p, 0), (sqrt_minus_one(p), 1))
    return g


def solve(n):
    if n == 0:
        return [(0, 0)]
    primes = []
    factor(n, primes)
    exps = {}
    for p in primes:
        exps[p] = exps.get(p, 0) + 1
    for p in exps:
        if p % 4 == 3 and exps[p] % 2 == 1:
            return []
    # n のノルムを持つ、ガウス整数の一覧（偏角が、0 以上 90 度未満のもの。単数倍は、あとで作る）
    results = [(1, 0)]
    for p in sorted(exps):
        e = exps[p]
        if p % 4 == 3:
            scale = p ** (e // 2)
            results = [(g[0] * scale, g[1] * scale) for g in results]
            continue
        pi = prime_norm(p)
        pi_conj = (pi[0], -pi[1])
        pows = [(1, 0)]
        for i in range(e):
            pows.append(gaussian_mul(pows[i], pi))
        pows_conj = [(x, -y) for (x, y) in pows]
        if p == 2:
            results = [gaussian_mul(g, pows[e]) for g in results]
            continue
        # pi^j * conj(pi)^(e-j)（j = 0 .. e）
        options = [gaussian_mul(pows[j], pows_conj[e - j]) for j in range(e + 1)]
        results = [gaussian_mul(g, a) for g in results for a in options]
    answers = []
    for g in results:
        x = g[0]
        y = g[1]
        for _ in range(4):
            x, y = -y, x
            if x >= 0 and y >= 0:
                answers.append((x, y))
    return answers


t = int(input())
out = []
for _ in range(t):
    n = int(input())
    answers = solve(n)
    out.append(str(len(answers)))
    for a, b in answers:
        out.append(str(a) + " " + str(b))
print("\n".join(out))
