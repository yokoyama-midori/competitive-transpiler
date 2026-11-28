# competitive-verifier: PROBLEM https://judge.yosupo.jp/problem/persistent_unionfind
import sys

input = sys.stdin.readline

n, q = map(int, input().split())
# 版 G_i を、頂点 i + 1 とし、G_-1 を頂点 0 とする。辺を追加する操作は、版の木の辺になる
children = [[] for _ in range(q + 1)]
queries_at = [[] for _ in range(q + 1)]
edge_u = [0] * (q + 1)
edge_v = [0] * (q + 1)
num_queries = 0
for i in range(q):
    t, k, u, v = map(int, input().split())
    if t == 0:
        children[k + 1].append(i + 1)
        edge_u[i + 1] = u
        edge_v[i + 1] = v
    else:
        queries_at[k + 1].append((num_queries, u, v))
        num_queries += 1

parent = list(range(n))
size = [1] * n
answers = [0] * num_queries


def find(x):
    while parent[x] != x:
        x = parent[x]
    return x


# 版の木を深さ優先で巡り、辺を追加しながら、元に戻せる併合を行う（経路圧縮はしない）
history = []
stack = [(0, 0)]
while stack:
    node, state = stack.pop()
    if state == 0:
        merged = -1
        if node != 0:
            ru = find(edge_u[node])
            rv = find(edge_v[node])
            if ru != rv:
                if size[ru] < size[rv]:
                    ru, rv = rv, ru
                parent[rv] = ru
                size[ru] += size[rv]
                merged = rv
        history.append(merged)
        for idx, u, v in queries_at[node]:
            answers[idx] = 1 if find(u) == find(v) else 0
        stack.append((node, 1))
        for child in children[node]:
            stack.append((child, 0))
    else:
        merged = history.pop()
        if merged != -1:
            root = parent[merged]
            size[root] -= size[merged]
            parent[merged] = merged
print("\n".join(map(str, answers)))
