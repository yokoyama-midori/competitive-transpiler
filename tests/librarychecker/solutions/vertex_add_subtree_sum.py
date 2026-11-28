# competitive-verifier: PROBLEM https://judge.yosupo.jp/problem/vertex_add_subtree_sum
import sys

input = sys.stdin.readline

n, q = map(int, input().split())
a = list(map(int, input().split()))
children = [[] for _ in range(n)]
for i, p in enumerate(map(int, input().split()), 1):
    children[p].append(i)

# オイラーツアー（行きがけ順）
tin = [0] * n
tout = [0] * n
order = 0
stack = [0]
it = [0] * n
tin[0] = 0
order = 1
while stack:
    v = stack[-1]
    if it[v] < len(children[v]):
        w = children[v][it[v]]
        it[v] += 1
        tin[w] = order
        order += 1
        stack.append(w)
    else:
        tout[v] = order
        stack.pop()

# Fenwick 木
tree = [0] * (n + 1)


def add(i, x):
    i += 1
    while i <= n:
        tree[i] += x
        i += i & -i


def prefix(i):
    s = 0
    while i > 0:
        s += tree[i]
        i -= i & -i
    return s


for v in range(n):
    add(tin[v], a[v])

out = []
for _ in range(q):
    query = input().split()
    if query[0] == "0":
        add(tin[int(query[1])], int(query[2]))
    else:
        u = int(query[1])
        out.append(prefix(tout[u]) - prefix(tin[u]))
print("\n".join(map(str, out)))
