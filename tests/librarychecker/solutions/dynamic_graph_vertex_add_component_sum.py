# competitive-verifier: PROBLEM https://judge.yosupo.jp/problem/dynamic_graph_vertex_add_component_sum
import sys

input = sys.stdin.readline

n, q = map(int, input().split())
a = list(map(int, input().split()))
queries = []
for _ in range(q):
    queries.append(tuple(map(int, input().split())))

# 各辺の存在する期間 [開始, 終了) と、頂点への加算の有効な期間を、時間の区間木に載せる
size = 1
while size < q:
    size *= 2
node_ops = [[] for _ in range(2 * size)]


def add_interval(l, r, op):
    l += size
    r += size
    while l < r:
        if l & 1:
            node_ops[l].append(op)
            l += 1
        if r & 1:
            r -= 1
            node_ops[r].append(op)
        l //= 2
        r //= 2


edge_start = {}
for t, qu in enumerate(queries):
    if qu[0] == 0:
        u, v = qu[1], qu[2]
        key = (u, v) if u < v else (v, u)
        edge_start[key] = t
    elif qu[0] == 1:
        u, v = qu[1], qu[2]
        key = (u, v) if u < v else (v, u)
        add_interval(edge_start.pop(key), t, (0, key[0], key[1]))
    elif qu[0] == 2:
        # 加算は、その時刻から最後まで有効
        add_interval(t, q, (1, qu[1], qu[2]))
for key, start in edge_start.items():
    add_interval(start, q, (0, key[0], key[1]))

# 巻き戻せる併合・検索（経路圧縮なし）
parent = list(range(n))
rank_size = [1] * n
total = a[:]
answers = {}


def find(x):
    while parent[x] != x:
        x = parent[x]
    return x


def solve(node, lo, hi):
    log = []
    for op in node_ops[node]:
        if op[0] == 0:
            ru = find(op[1])
            rv = find(op[2])
            if ru != rv:
                if rank_size[ru] < rank_size[rv]:
                    ru, rv = rv, ru
                parent[rv] = ru
                rank_size[ru] += rank_size[rv]
                total[ru] += total[rv]
                log.append((0, ru, rv))
        else:
            r = find(op[1])
            total[r] += op[2]
            log.append((1, r, op[2]))
    if hi - lo == 1:
        if lo < q and queries[lo][0] == 3:
            answers[lo] = total[find(queries[lo][1])]
    else:
        mid = (lo + hi) // 2
        solve(2 * node, lo, mid)
        solve(2 * node + 1, mid, hi)
    for kind, x, y in reversed(log):
        if kind == 0:
            total[x] -= total[y]
            rank_size[x] -= rank_size[y]
            parent[y] = y
        else:
            total[x] -= y


solve(1, 0, size)
print("\n".join(str(answers[t]) for t in sorted(answers)))
