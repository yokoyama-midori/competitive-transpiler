# competitive-verifier: PROBLEM https://judge.yosupo.jp/problem/tree_diameter
import sys

input = sys.stdin.readline

n = int(input())
adj = [[] for _ in range(n)]
for _ in range(n - 1):
    a, b, c = map(int, input().split())
    adj[a].append((b, c))
    adj[b].append((a, c))


def farthest(s):
    dist = [-1] * n
    prev = [-1] * n
    dist[s] = 0
    stack = [s]
    while stack:
        v = stack.pop()
        for w, c in adj[v]:
            if dist[w] < 0:
                dist[w] = dist[v] + c
                prev[w] = v
                stack.append(w)
    best = s
    for v in range(n):
        if dist[v] > dist[best]:
            best = v
    return best, dist, prev


u, _, _ = farthest(0)
v, dist, prev = farthest(u)
path = [v]
while path[-1] != u:
    path.append(prev[path[-1]])
print(dist[v], len(path))
print(*path)
