# competitive-verifier: PROBLEM https://judge.yosupo.jp/problem/scc
import sys

input = sys.stdin.readline

n, m = map(int, input().split())
adj = [[] for _ in range(n)]
for _ in range(m):
    a, b = map(int, input().split())
    adj[a].append(b)

# Tarjan 法（反復版）
index = [-1] * n
low = [0] * n
on_stack = [False] * n
comp = [-1] * n
stack = []
comps = []
counter = 0
for s in range(n):
    if index[s] != -1:
        continue
    call = [(s, 0)]
    while call:
        v, i = call.pop()
        if i == 0:
            index[v] = low[v] = counter
            counter += 1
            stack.append(v)
            on_stack[v] = True
        if i < len(adj[v]):
            call.append((v, i + 1))
            w = adj[v][i]
            if index[w] == -1:
                call.append((w, 0))
            elif on_stack[w]:
                low[v] = min(low[v], index[w])
        else:
            if low[v] == index[v]:
                c = []
                while True:
                    w = stack.pop()
                    on_stack[w] = False
                    c.append(w)
                    if w == v:
                        break
                comps.append(c)
            if call:
                u = call[-1][0]
                low[u] = min(low[u], low[v])

comps.reverse()
print(len(comps))
for c in comps:
    print(len(c), *c)
