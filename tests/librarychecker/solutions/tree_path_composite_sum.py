# competitive-verifier: PROBLEM https://judge.yosupo.jp/problem/tree_path_composite_sum
import sys

input = sys.stdin.readline


MOD = 998244353

n = int(input())
a = list(map(int, input().split()))
adj = [[] for _ in range(n)]
for _ in range(n - 1):
    u, v, b, c = map(int, input().split())
    adj[u].append((v, b, c))
    adj[v].append((u, b, c))

# 根 0 から。parent_b, parent_c は、親との辺の関数
parent = [-1] * n
parent_b = [0] * n
parent_c = [0] * n
order = [0]
for v in order:
    for w, b, c in adj[v]:
        if w != parent[v]:
            parent[w] = v
            parent_b[w] = b
            parent_c[w] = c
            order.append(w)
size = [1] * n
down = a[:]  # down[v] = sum_{y in 部分木(v)} P(v, y)
for v in reversed(order):
    p = parent[v]
    if p != -1:
        size[p] += size[v]
        down[p] = (down[p] + parent_b[v] * down[v] + parent_c[v] * size[v]) % MOD
full = [0] * n
full[0] = down[0]
for v in order:
    p = parent[v]
    if p == -1:
        continue
    b = parent_b[v]
    c = parent_c[v]
    # p から v 側を除いた和を、辺の関数で v へ持ってくる
    from_p = (full[p] - (b * down[v] + c * size[v])) % MOD
    outside = (b * from_p + c * (n - size[v])) % MOD
    full[v] = (down[v] + outside) % MOD
print(*full)
