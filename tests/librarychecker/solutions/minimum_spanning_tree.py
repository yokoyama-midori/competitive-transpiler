# competitive-verifier: PROBLEM https://judge.yosupo.jp/problem/minimum_spanning_tree
import sys

input = sys.stdin.readline

n, m = map(int, input().split())
edges = []
for i in range(m):
    a, b, c = map(int, input().split())
    edges.append((c, a, b, i))
edges.sort()

parent = list(range(n))


def find(x):
    while parent[x] != x:
        parent[x] = parent[parent[x]]
        x = parent[x]
    return x


total = 0
chosen = []
for c, a, b, i in edges:
    ra, rb = find(a), find(b)
    if ra != rb:
        parent[ra] = rb
        total += c
        chosen.append(i)
print(total)
print(*chosen)
