# competitive-verifier: PROBLEM https://judge.yosupo.jp/problem/rooted_tree_isomorphism_classification
import sys

input = sys.stdin.readline


n = int(input())
parent = [-1] + (list(map(int, input().split())) if n > 1 else [])
children = [[] for _ in range(n)]
for v in range(1, n):
    children[parent[v]].append(v)

# 根から幅優先の順を作り、葉に近い側から、子の部分木の番号の並びに番号を付ける
order = [0]
for v in order:
    for w in children[v]:
        order.append(w)
ids = {}
label = [0] * n
for v in reversed(order):
    key = tuple(sorted(label[w] for w in children[v]))
    if key not in ids:
        ids[key] = len(ids)
    label[v] = ids[key]
print(len(ids))
print(*label)
