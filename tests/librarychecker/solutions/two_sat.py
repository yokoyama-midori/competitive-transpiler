# competitive-verifier: PROBLEM https://judge.yosupo.jp/problem/two_sat
import sys

input = sys.stdin.readline

_, _, n, m = input().split()
n = int(n)
m = int(m)
size = 2 * n


def node(x):
    # リテラル x（1 始まり、負なら否定）を頂点番号にする
    return 2 * (x - 1) if x > 0 else 2 * (-x - 1) + 1


adj = [[] for _ in range(size)]
for _ in range(m):
    a, b, _ = map(int, input().split())
    adj[node(a) ^ 1].append(node(b))
    adj[node(b) ^ 1].append(node(a))

index = [-1] * size
low = [0] * size
on_stack = [False] * size
comp = [-1] * size
stack = []
counter = 0
ncomp = 0
for s in range(size):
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
                while True:
                    w = stack.pop()
                    on_stack[w] = False
                    comp[w] = ncomp
                    if w == v:
                        break
                ncomp += 1
            if call:
                u = call[-1][0]
                low[u] = min(low[u], low[v])

ok = True
ans = []
for x in range(n):
    if comp[2 * x] == comp[2 * x + 1]:
        ok = False
        break
    # Tarjan 法では、トポロジカル順で後ろの成分ほど番号が小さい
    ans.append(x + 1 if comp[2 * x] < comp[2 * x + 1] else -(x + 1))
if ok:
    print("s SATISFIABLE")
    print("v", *ans, 0)
else:
    print("s UNSATISFIABLE")
