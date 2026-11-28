# competitive-verifier: PROBLEM https://judge.yosupo.jp/problem/unionfind_with_potential
import sys

input = sys.stdin.readline

MOD = 998244353

n, q = map(int, input().split())
parent = list(range(n))
size = [1] * n
pot = [0] * n  # a[x] - a[parent[x]] (mod MOD)


def find(x):
    path = []
    while parent[x] != x:
        path.append(x)
        x = parent[x]
    root = x
    # 根に近い頂点から順に、根への差を求めて、親を根に付け替える
    for node in reversed(path):
        p = parent[node]
        if p != root:
            pot[node] = (pot[node] + pot[p]) % MOD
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
        x = int(t[3])
        if ru == rv:
            out.append(1 if (pot[u] - pot[v]) % MOD == x else 0)
        else:
            # a[ru] - a[rv] = pot[v] + x - pot[u]
            d = (pot[v] + x - pot[u]) % MOD
            if size[ru] <= size[rv]:
                parent[ru] = rv
                pot[ru] = d
                size[rv] += size[ru]
            else:
                parent[rv] = ru
                pot[rv] = (-d) % MOD
                size[ru] += size[rv]
            out.append(1)
    else:
        if ru == rv:
            out.append((pot[u] - pot[v]) % MOD)
        else:
            out.append(-1)
print("\n".join(map(str, out)))
