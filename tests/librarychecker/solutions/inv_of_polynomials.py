# competitive-verifier: PROBLEM https://judge.yosupo.jp/problem/inv_of_polynomials
import sys

sys.setrecursionlimit(10000)
input = sys.stdin.readline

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


def trim(a):
    while len(a) > 0 and a[-1] == 0:
        a.pop()
    return a


def pmul(a, b):
    # 多項式の積（零多項式は []）
    if len(a) == 0 or len(b) == 0:
        return []
    if min(len(a), len(b)) <= 24:
        res = [0] * (len(a) + len(b) - 1)
        for i in range(len(a)):
            x = a[i]
            if x == 0:
                continue
            for j in range(len(b)):
                res[i + j] = (res[i + j] + x * b[j]) % MOD
        return trim(res)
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
    return trim(fa[:need])


def padd(a, b):
    n = max(len(a), len(b))
    res = [0] * n
    for i in range(len(a)):
        res[i] = a[i]
    for i in range(len(b)):
        x = res[i] + b[i]
        if x >= MOD:
            x -= MOD
        res[i] = x
    return trim(res)


def psub(a, b):
    n = max(len(a), len(b))
    res = [0] * n
    for i in range(len(a)):
        res[i] = a[i]
    for i in range(len(b)):
        x = res[i] - b[i]
        if x < 0:
            x += MOD
        res[i] = x
    return trim(res)


def poly_inv(f, n):
    # f * g ≡ 1 (mod x^n)（f[0] != 0）
    g = [pow(f[0], MOD - 2, MOD)]
    m = 1
    while m < n:
        m *= 2
        h = f[:m] + [0] * (m - len(f[:m]))
        fg = pmul(h, g)[:m]
        fg = fg + [0] * (m - len(fg))
        fg = [(-x) % MOD for x in fg]
        fg[0] = (fg[0] + 2) % MOD
        g = pmul(g, fg)[:m]
        g = g + [0] * (m - len(g))
    return g[:n]


def pdivmod(a, b):
    # a = q * b + r。b は零でない。(q, r)
    na = len(a)
    nb = len(b)
    if na < nb:
        return [], a[:]
    k = na - nb + 1
    if min(k, nb) <= 32:
        q = [0] * k
        r = a[:]
        inv_lead = pow(b[-1], MOD - 2, MOD)
        for i in range(k - 1, -1, -1):
            c = r[i + nb - 1] * inv_lead % MOD
            q[i] = c
            if c:
                for j in range(nb):
                    r[i + j] = (r[i + j] - c * b[j]) % MOD
        return trim(q), trim(r[:nb - 1])
    ra = a[::-1][:k]
    rb = b[::-1][:k]
    rb = rb + [0] * (k - len(rb))
    iq = poly_inv(rb, k)
    q = pmul(ra, iq)[:k]
    q = q + [0] * (k - len(q))
    q = q[::-1]
    prod = pmul(q, b)
    r = psub(a, prod)
    return trim(q), r


def mat_mul(x, y):
    # 2 x 2 の行列の積（x = [x00, x01, x10, x11]）
    return [
        padd(pmul(x[0], y[0]), pmul(x[1], y[2])),
        padd(pmul(x[0], y[1]), pmul(x[1], y[3])),
        padd(pmul(x[2], y[0]), pmul(x[3], y[2])),
        padd(pmul(x[2], y[1]), pmul(x[3], y[3])),
    ]


def mat_apply(m, a, b):
    return padd(pmul(m[0], a), pmul(m[1], b)), padd(pmul(m[2], a), pmul(m[3], b))


IDENTITY = [[1], [], [], [1]]


def hgcd(a, b):
    # deg a > deg b。M (a, b) = (c, d)、deg d < m <= deg c のような M を返す（m = ceil((deg a + 1) / 2)）
    m = len(a) // 2
    if len(b) <= m:
        return [[1], [], [], [1]]
    a1 = a[m:]
    b1 = b[m:]
    r_mat = hgcd(a1, b1)
    c, d = mat_apply(r_mat, a, b)
    if len(d) <= m:
        return r_mat
    q, r = pdivmod(c, d)
    qm = [[], [1], [1], psub([], q)]
    r_mat = mat_mul(qm, r_mat)
    c, d = d, r
    if len(d) <= m:
        return r_mat
    k = 2 * m - len(c) + 1
    c1 = c[k:]
    d1 = d[k:]
    r2 = hgcd(c1, d1)
    return mat_mul(r2, r_mat)


def trim_copy(a):
    a = a[:]
    while len(a) > 0 and a[-1] == 0:
        a.pop()
    return a


def divmod_naive(a, b):
    # a = q * b + r（b は 0 でない）
    a = a[:]
    inv_lead = pow(b[-1], MOD - 2, MOD)
    q = [0] * max(0, len(a) - len(b) + 1)
    for i in range(len(a) - len(b), -1, -1):
        c = a[i + len(b) - 1] * inv_lead % MOD
        q[i] = c
        if c:
            for j in range(len(b)):
                a[i + j] = (a[i + j] - c * b[j]) % MOD
    return q, trim_copy(a[:max(0, len(b) - 1)])


def sub_mul(a, b, c):
    # a - b * c
    res = a + [0] * (len(b) + len(c) - 1 - len(a)) if len(a) < len(b) + len(c) - 1 else a[:]
    for i, x in enumerate(b):
        if x == 0:
            continue
        for j, y in enumerate(c):
            res[i + j] = (res[i + j] - x * y) % MOD
    return trim_copy(res)



def solve_old(f, g):
    # 拡張ユークリッドの互除法。s * f ≡ r (mod g) を保つ
    r0 = trim_copy(g)
    r1 = trim_copy(f)
    s0 = []
    s1 = [1]
    while len(r1) > 0:
        q, r = divmod_naive(r0, r1)
        s2 = sub_mul(s0, q, s1)
        r0, r1 = r1, r
        s0, s1 = s1, s2
    # r0 が、f と g の最大公約式。定数でなければ、逆元はない
    if len(r0) != 1:
        print(-1)
    else:
        inv_c = pow(r0[0], MOD - 2, MOD)
        h = [x * inv_c % MOD for x in s0]
        h = trim_copy(h)
        # deg(h) < deg(g) を保証する
        if len(h) >= len(trim_copy(g)):
            h = divmod_naive(h, trim_copy(g))[1]
        print(len(h))
        print(*h)


def solve_fast(f, g):
    # f, g は、trim 済み。g の長さは大きい
    if len(f) >= len(g):
        f = pdivmod(f, g)[1]
    if len(f) == 0:
        print(-1)
        return
    a = g
    b = f
    t = [[1], [], [], [1]]
    while len(b) > 0:
        mat = hgcd(a, b)
        a, b = mat_apply(mat, a, b)
        t = mat_mul(mat, t)
        if len(b) == 0:
            break
        q, r = pdivmod(a, b)
        qm = [[], [1], [1], psub([], q)]
        t = mat_mul(qm, t)
        a, b = b, r
    if len(a) != 1:
        print(-1)
        return
    inv_c = pow(a[0], MOD - 2, MOD)
    h = [x * inv_c % MOD for x in t[1]]
    h = trim(h)
    if len(h) >= len(g):
        h = pdivmod(h, g)[1]
    print(len(h))
    print(*h)


n, m = map(int, input().split())
f_in = list(map(int, input().split()))
g_in = list(map(int, input().split()))
f_t = trim(f_in[:])
g_t = trim(g_in[:])
if len(g_t) > 200 and len(f_t) > 0:
    solve_fast(f_t, g_t)
else:
    solve_old(f_in, g_in)
