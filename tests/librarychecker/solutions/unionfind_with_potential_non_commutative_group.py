# competitive-verifier: PROBLEM https://judge.yosupo.jp/problem/unionfind_with_potential_non_commutative_group
import sys

input = sys.stdin.readline


MOD = 998244353

n, q = map(int, input().split())
parent = list(range(n))
size = [1] * n
# pot[x] は、a[x] = a[parent[x]] * pot[x] を満たす 2 x 2 行列（(p, q, r, s) の 4 つ組）
IDENTITY = (1, 0, 0, 1)
pot = [IDENTITY] * n


def mul(x, y):
    return (
        (x[0] * y[0] + x[1] * y[2]) % MOD,
        (x[0] * y[1] + x[1] * y[3]) % MOD,
        (x[2] * y[0] + x[3] * y[2]) % MOD,
        (x[2] * y[1] + x[3] * y[3]) % MOD,
    )


def inverse(x):
    # 行列式が 1 なので、余因子行列が逆行列になる
    return (x[3], (MOD - x[1]) % MOD, (MOD - x[2]) % MOD, x[0])


def find(x):
    path = []
    while parent[x] != x:
        path.append(x)
        x = parent[x]
    root = x
    for node in reversed(path):
        p = parent[node]
        if p != root:
            pot[node] = mul(pot[p], pot[node])
            parent[node] = root
    return root


out = []
for _ in range(q):
    t = input().split()
    u = int(t[1])
    v = int(t[2])
    ru = find(u)
    rv = find(v)
    if t[0] == "0":
        x = (int(t[3]), int(t[4]), int(t[5]), int(t[6]))
        pu = pot[u]
        pv = pot[v]
        if ru == rv:
            out.append("1" if pu == mul(pv, x) else "0")
        else:
            # a[ru] = a[rv] * (pv * x * pu^-1)
            link = mul(mul(pv, x), inverse(pu))
            if size[ru] <= size[rv]:
                parent[ru] = rv
                pot[ru] = link
                size[rv] += size[ru]
            else:
                parent[rv] = ru
                pot[rv] = inverse(link)
                size[ru] += size[rv]
            out.append("1")
    else:
        if ru == rv:
            r = mul(inverse(pot[v]), pot[u])
            out.append(f"{r[0]} {r[1]} {r[2]} {r[3]}")
        else:
            out.append("-1")
print("\n".join(out))
