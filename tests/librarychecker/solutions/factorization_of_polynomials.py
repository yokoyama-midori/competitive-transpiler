# competitive-verifier: PROBLEM https://judge.yosupo.jp/problem/factorization_of_polynomials
import random
import sys

data = sys.stdin.read().split()
N = int(data[0])
P = int(data[1])
coef = [int(data[2 + i]) % P for i in range(N + 1)]


def trim(a):
    while len(a) > 0 and a[-1] == 0:
        a.pop()
    return a


def poly_sub(a, b):
    n = max(len(a), len(b))
    r = [0] * n
    for i in range(len(a)):
        r[i] = a[i]
    for i in range(len(b)):
        r[i] = (r[i] - b[i]) % P
    return trim(r)


def poly_mul(a, b):
    if len(a) == 0 or len(b) == 0:
        return []
    r = [0] * (len(a) + len(b) - 1)
    for i in range(len(a)):
        ai = a[i]
        if ai == 0:
            continue
        for j in range(len(b)):
            r[i + j] = (r[i + j] + ai * b[j]) % P
    return trim(r)


def poly_divmod(a, b):
    # b は零でない。(商, 余り)
    a = a[:]
    db = len(b) - 1
    inv_lead = pow(b[-1], P - 2, P)
    if len(a) - 1 < db:
        return [], trim(a)
    q = [0] * (len(a) - db)
    for i in range(len(a) - 1, db - 1, -1):
        if a[i] == 0:
            continue
        c = a[i] * inv_lead % P
        q[i - db] = c
        for j in range(db + 1):
            a[i - db + j] = (a[i - db + j] - c * b[j]) % P
    return trim(q), trim(a)


def poly_mod(a, b):
    return poly_divmod(a, b)[1]


def monic(a):
    if len(a) == 0:
        return a
    inv = pow(a[-1], P - 2, P)
    return [x * inv % P for x in a]


def poly_gcd(a, b):
    a = trim(a[:])
    b = trim(b[:])
    while len(b) > 0:
        a, b = b, poly_mod(a, b)
    return monic(a)


def poly_powmod(base, e, mod):
    result = [1]
    b = poly_mod(base, mod)
    while e > 0:
        if e & 1:
            result = poly_mod(poly_mul(result, b), mod)
        b = poly_mod(poly_mul(b, b), mod)
        e >>= 1
    return result


def derivative(a):
    r = [(i * a[i]) % P for i in range(1, len(a))]
    return trim(r)


factors = {}  # 多項式（タプル）-> 重複度


def add_factor(g, mult):
    key = tuple(g)
    factors[key] = factors.get(key, 0) + mult


def equal_degree(g, d, mult):
    # g は、次数 d の既約多項式の積（monic、平方因子なし）
    deg = len(g) - 1
    if deg == d:
        add_factor(g, mult)
        return
    while True:
        a = [random.randint(0, P - 1) for _ in range(deg)]
        a = trim(a)
        if len(a) < 2:
            continue
        if P == 2:
            # トレース a + a^2 + ... + a^(2^(d-1))
            t = poly_mod(a, g)
            cur = t
            for _ in range(d - 1):
                cur = poly_mod(poly_mul(cur, cur), g)
                t = poly_sub(t, [(P - x) % P for x in cur])
            s = t
        else:
            # a^((P^d - 1) / 2) = (Π_k a^(P^k))^((P - 1) / 2)
            cur = poly_mod(a, g)
            norm = cur
            for _ in range(d - 1):
                cur = poly_powmod(cur, P, g)
                norm = poly_mod(poly_mul(norm, cur), g)
            s = poly_powmod(norm, (P - 1) // 2, g)
            s = poly_sub(s, [1])
        h = poly_gcd(g, s)
        if len(h) > 1 and len(h) < len(g):
            equal_degree(h, d, mult)
            equal_degree(poly_divmod(g, h)[0], d, mult)
            return


def distinct_degree(f, mult):
    # f は、monic で平方因子なし
    h = [0, 1]
    d = 1
    while len(f) - 1 >= 2 * d:
        h = poly_powmod(h, P, f)
        g = poly_gcd(f, poly_sub(h, [0, 1]))
        if len(g) > 1:
            equal_degree(g, d, mult)
            f = poly_divmod(f, g)[0]
            h = poly_mod(h, f)
        d += 1
    if len(f) > 1:
        add_factor(f, mult)


def squarefree(f, mult):
    # f は monic
    if len(f) <= 1:
        return
    df = derivative(f)
    if len(df) == 0:
        # f = h(x^P)
        h = [f[i] for i in range(0, len(f), P)]
        squarefree(h, mult * P)
        return
    w = poly_gcd(f, df)
    y = poly_divmod(f, w)[0]
    i = 1
    while len(y) > 1:
        z = poly_gcd(y, w)
        fac = poly_divmod(y, z)[0]
        if len(fac) > 1:
            distinct_degree(monic(fac), mult * i)
        y = z
        w = poly_divmod(w, z)[0]
        i += 1
    if len(w) > 1:
        h = [w[j] for j in range(0, len(w), P)]
        squarefree(monic(h), mult * P)


squarefree(monic(trim(coef)), 1)
out = [str(len(factors))]
for g in sorted(factors.keys()):
    out.append(str(factors[g]) + " " + str(len(g) - 1) + " " + " ".join(map(str, g)))
print("\n".join(out))
