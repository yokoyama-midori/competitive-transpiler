# competitive-verifier: PROBLEM https://judge.yosupo.jp/problem/general_matching
import sys

input = sys.stdin.readline


n, m = map(int, input().split())
adj = [[] for _ in range(n)]
for _ in range(m):
    u, v = map(int, input().split())
    adj[u].append(v)
    adj[v].append(u)

# Edmonds の花の縮約（O(V^3)）。配列は、モジュール直下に置く
match = [-1] * n
parent = [-1] * n
base = list(range(n))
used = [False] * n
blossom = [False] * n


def lca(a, b):
    seen = [False] * n
    while True:
        a = base[a]
        seen[a] = True
        if match[a] == -1:
            break
        a = parent[match[a]]
    while True:
        b = base[b]
        if seen[b]:
            return b
        b = parent[match[b]]


def mark_path(v, b, child):
    while base[v] != b:
        blossom[base[v]] = True
        blossom[base[match[v]]] = True
        parent[v] = child
        child = match[v]
        v = parent[match[v]]


def find_path(root):
    for i in range(n):
        used[i] = False
        parent[i] = -1
        base[i] = i
    used[root] = True
    queue = [root]
    head = 0
    while head < len(queue):
        v = queue[head]
        head += 1
        for to in adj[v]:
            if base[v] == base[to] or match[v] == to:
                continue
            if to == root or (match[to] != -1 and parent[match[to]] != -1):
                cur = lca(v, to)
                for i in range(n):
                    blossom[i] = False
                mark_path(v, cur, to)
                mark_path(to, cur, v)
                for i in range(n):
                    if blossom[base[i]]:
                        base[i] = cur
                        if not used[i]:
                            used[i] = True
                            queue.append(i)
            elif parent[to] == -1:
                parent[to] = v
                if match[to] == -1:
                    return to
                used[match[to]] = True
                queue.append(match[to])
    return -1


# 貪欲に、初期の対応を作る
for v in range(n):
    if match[v] == -1:
        for to in adj[v]:
            if match[to] == -1:
                match[to] = v
                match[v] = to
                break

for v in range(n):
    if match[v] == -1:
        end = find_path(v)
        while end != -1:
            pv = parent[end]
            ppv = match[pv]
            match[end] = pv
            match[pv] = end
            end = ppv

pairs = [(v, match[v]) for v in range(n) if match[v] > v]
print(len(pairs))
for a, b in pairs:
    print(a, b)
