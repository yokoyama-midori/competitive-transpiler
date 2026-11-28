# competitive-verifier: PROBLEM https://judge.yosupo.jp/problem/unionfind
import sys

input = sys.stdin.readline


def find(parent, x):
    while parent[x] != x:
        parent[x] = parent[parent[x]]
        x = parent[x]
    return x


n, q = map(int, input().split())
parent = list(range(n))
size = [1] * n
out = []
for _ in range(q):
    t, u, v = map(int, input().split())
    ru, rv = find(parent, u), find(parent, v)
    if t == 0:
        if ru != rv:
            if size[ru] < size[rv]:
                ru, rv = rv, ru
            parent[rv] = ru
            size[ru] += size[rv]
    else:
        out.append(1 if ru == rv else 0)
print("\n".join(map(str, out)))
