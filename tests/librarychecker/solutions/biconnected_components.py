# competitive-verifier: PROBLEM https://judge.yosupo.jp/problem/biconnected_components
import sys

input = sys.stdin.readline

n, m = map(int, input().split())
adj = [[] for _ in range(n)]
for _ in range(m):
    a, b = map(int, input().split())
    adj[a].append(b)
    adj[b].append(a)

order = [-1] * n
low = [0] * n
counter = 0
vstack = []
comps = []
for s in range(n):
    if order[s] != -1:
        continue
    if not adj[s]:
        comps.append([s])
        order[s] = counter
        counter += 1
        continue
    order[s] = low[s] = counter
    counter += 1
    vstack.append(s)
    call = [(s, -1, 0)]
    while call:
        v, parent, i = call.pop()
        if i < len(adj[v]):
            call.append((v, parent, i + 1))
            w = adj[v][i]
            if w == parent:
                continue
            if order[w] == -1:
                order[w] = low[w] = counter
                counter += 1
                vstack.append(w)
                call.append((w, v, 0))
            else:
                low[v] = min(low[v], order[w])
        elif call:
            u = call[-1][0]
            low[u] = min(low[u], low[v])
            if low[v] >= order[u]:
                comp = [u]
                while True:
                    x = vstack.pop()
                    comp.append(x)
                    if x == v:
                        break
                comps.append(comp)
print(len(comps))
for c in comps:
    print(len(c), *c)
