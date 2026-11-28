# competitive-verifier: PROBLEM https://judge.yosupo.jp/problem/counting_eulerian_circuits
import sys

input = sys.stdin.readline

MOD = 998244353

n, m = map(int, input().split())
out_deg = [0] * n
in_deg = [0] * n
edges = []
for _ in range(m):
    u, v = map(int, input().split())
    edges.append((u, v))
    out_deg[u] += 1
    in_deg[v] += 1

if m == 0:
    print(1)
elif any(out_deg[v] != in_deg[v] for v in range(n)):
    print(0)
else:
    # BEST の定理: 閉路の個数 = (ある頂点を根とする有向全域木の個数) * prod (deg(v) - 1)!
    verts = [v for v in range(n) if out_deg[v] > 0]
    index = {v: i for i, v in enumerate(verts)}
    k = len(verts)
    # 辺でつながっているか（無向とみなして）
    parent = list(range(n))

    def find(x):
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    for u, v in edges:
        parent[find(u)] = find(v)
    roots = set(find(v) for v in verts)
    if len(roots) != 1:
        print(0)
    else:
        lap = [[0] * k for _ in range(k)]
        for u, v in edges:
            if u == v:
                continue
            i = index[u]
            j = index[v]
            lap[i][i] += 1
            lap[i][j] -= 1
        size = k - 1
        a = [[lap[i][j] % MOD for j in range(size)] for i in range(size)]
        det = 1
        for col in range(size):
            pivot = -1
            for r in range(col, size):
                if a[r][col] != 0:
                    pivot = r
                    break
            if pivot == -1:
                det = 0
                break
            if pivot != col:
                a[pivot], a[col] = a[col], a[pivot]
                det = -det % MOD
            det = det * a[col][col] % MOD
            inv = pow(a[col][col], MOD - 2, MOD)
            for r in range(col + 1, size):
                if a[r][col] != 0:
                    f = a[r][col] * inv % MOD
                    for c in range(col, size):
                        a[r][c] = (a[r][c] - f * a[col][c]) % MOD
        fact = [1] * (m + 1)
        for i in range(1, m + 1):
            fact[i] = fact[i - 1] * i % MOD
        ans = det % MOD
        for v in verts:
            ans = ans * fact[out_deg[v] - 1] % MOD
        print(ans)
