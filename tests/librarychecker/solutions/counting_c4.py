# competitive-verifier: PROBLEM https://judge.yosupo.jp/problem/counting_c4
import sys

data = sys.stdin.buffer.read().split()
n = int(data[0])
m = int(data[1])
eu = [0] * m
ev = [0] * m
pair_id = {}  # 重複を除いた頂点の対 -> 番号
mult = []
edge_pair = [-1] * m  # 各辺が属する対の番号（自己ループは -1）
for i in range(m):
    u = int(data[2 + 2 * i])
    v = int(data[3 + 2 * i])
    eu[i] = u
    ev[i] = v
    if u == v:
        continue
    key = u * n + v if u < v else v * n + u
    pid = pair_id.get(key, -1)
    if pid == -1:
        pid = len(mult)
        pair_id[key] = pid
        mult.append(0)
    mult[pid] += 1
    edge_pair[i] = pid
num_pairs = len(mult)
pair_a = [0] * num_pairs
pair_b = [0] * num_pairs
deg = [0] * n
for key in pair_id:
    pid = pair_id[key]
    a = key // n
    b = key % n
    pair_a[pid] = a
    pair_b[pid] = b
    deg[a] += 1
    deg[b] += 1

# 次数（重複のない隣接の数）の小さい順に順位を付ける
order = sorted(range(n), key=lambda v: (deg[v], v))
rank = [0] * n
for i in range(n):
    rank[order[i]] = i
# 隣接リストを、隣の頂点の順位の昇順にする（順位が大きくなったら、打ち切れる）
adj_to = [[] for _ in range(n)]
adj_pid = [[] for _ in range(n)]
by_vertex = [[] for _ in range(n)]
for pid in range(num_pairs):
    by_vertex[pair_a[pid]].append(pid)
    by_vertex[pair_b[pid]].append(pid)
for v in order:
    for pid in by_vertex[v]:
        w = pair_a[pid] + pair_b[pid] - v
        adj_to[w].append(v)
        adj_pid[w].append(pid)

# 4 サイクルを、順位が最大の頂点 u と、その向かいの頂点 w で数える。
# u -> x -> w の経路の重みは mult(u, x) * mult(x, w)。2 本の経路（中間の頂点 x, y が異なる）で、サイクルができる
contribution = [0] * num_pairs
cnt = [0] * n
for u in range(n):
    ru = rank[u]
    touched = []
    # 1 回目: w ごとの経路の重みの合計
    xs = adj_to[u]
    xp = adj_pid[u]
    for k in range(len(xs)):
        x = xs[k]
        if rank[x] >= ru:
            break
        mux = mult[xp[k]]
        ws = adj_to[x]
        wp = adj_pid[x]
        for t in range(len(ws)):
            w = ws[t]
            if rank[w] >= ru:
                break
            if w == u:
                continue
            if cnt[w] == 0:
                touched.append(w)
            cnt[w] += mux * mult[wp[t]]
    if len(touched) == 0:
        continue
    # 2 回目: 他の経路の重みを足す
    for k in range(len(xs)):
        x = xs[k]
        if rank[x] >= ru:
            break
        pu = xp[k]
        mux = mult[pu]
        ws = adj_to[x]
        wp = adj_pid[x]
        for t in range(len(ws)):
            w = ws[t]
            if rank[w] >= ru:
                break
            if w == u:
                continue
            mxw = mult[wp[t]]
            others = cnt[w] - mux * mxw
            if others != 0:
                contribution[pu] += mxw * others
                contribution[wp[t]] += mux * others
    for w in touched:
        cnt[w] = 0
out = []
for i in range(m):
    if edge_pair[i] == -1:
        out.append(0)
    else:
        out.append(contribution[edge_pair[i]])
print(*out)
