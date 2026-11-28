# competitive-verifier: PROBLEM https://judge.yosupo.jp/problem/cycle_detection
import sys

input = sys.stdin.readline

n, m = map(int, input().split())
adj = [[] for _ in range(n)]
for i in range(m):
    u, v = map(int, input().split())
    adj[u].append((v, i))

# 0: 未訪問、1: 探索中、2: 完了
state = [0] * n
parent_edge = [-1] * n
parent_vertex = [-1] * n
cycle = []
for s in range(n):
    if state[s] != 0 or cycle:
        continue
    state[s] = 1
    stack = [(s, 0)]
    while stack and not cycle:
        v, i = stack.pop()
        if i < len(adj[v]):
            stack.append((v, i + 1))
            w, e = adj[v][i]
            if state[w] == 0:
                state[w] = 1
                parent_edge[w] = e
                parent_vertex[w] = v
                stack.append((w, 0))
            elif state[w] == 1:
                cycle.append(e)
                x = v
                while x != w:
                    cycle.append(parent_edge[x])
                    x = parent_vertex[x]
                cycle.reverse()
        else:
            state[v] = 2

if cycle:
    print(len(cycle))
    print("\n".join(map(str, cycle)))
else:
    print(-1)
