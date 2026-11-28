# competitive-verifier: PROBLEM https://judge.yosupo.jp/problem/euclidean_mst
import sys

data = sys.stdin.buffer.read().split()
n = int(data[0])
X = [int(data[1 + 2 * i]) for i in range(n)]
Y = [int(data[2 + 2 * i]) for i in range(n)]
if n == 1:
    sys.exit()

LEAF = 6
INF = 1 << 62
order = list(range(n))
# k-d 木の節点（番号は、作った順）
n_lo = []
n_hi = []
n_left = []
n_right = []
n_x0 = []
n_x1 = []
n_y0 = []
n_y1 = []
n_axis = []  # 分割した軸（0 が x、1 が y）
n_split = []  # 分割の境目の座標
stack = [(0, n, -1, 0)]
while stack:
    lo, hi, parent, side = stack.pop()
    nid = len(n_lo)
    x0 = X[order[lo]]
    x1 = x0
    y0 = Y[order[lo]]
    y1 = y0
    for j in range(lo + 1, hi):
        p = order[j]
        if X[p] < x0:
            x0 = X[p]
        if X[p] > x1:
            x1 = X[p]
        if Y[p] < y0:
            y0 = Y[p]
        if Y[p] > y1:
            y1 = Y[p]
    n_lo.append(lo)
    n_hi.append(hi)
    n_left.append(-1)
    n_right.append(-1)
    n_x0.append(x0)
    n_x1.append(x1)
    n_y0.append(y0)
    n_y1.append(y1)
    n_axis.append(0)
    n_split.append(0)
    if parent >= 0:
        if side == 0:
            n_left[parent] = nid
        else:
            n_right[parent] = nid
    if hi - lo > LEAF:
        keys = []
        if x1 - x0 >= y1 - y0:
            keys = [(X[order[j]], order[j]) for j in range(lo, hi)]
        else:
            keys = [(Y[order[j]], order[j]) for j in range(lo, hi)]
            n_axis[nid] = 1
        keys.sort()
        for j in range(lo, hi):
            order[j] = keys[j - lo][1]
        mid = (lo + hi) // 2
        n_split[nid] = keys[mid - lo][0]
        stack.append((mid, hi, nid, 1))
        stack.append((lo, mid, nid, 0))
num_nodes = len(n_lo)

parent_set = list(range(n))


def find(v):
    while parent_set[v] != v:
        parent_set[v] = parent_set[parent_set[v]]
        v = parent_set[v]
    return v


comp = list(range(n))
node_comp = [0] * num_nodes
cd = [INF] * n  # 成分ごとの、最も短い辺の長さの 2 乗と、端点
cu = [-1] * n
cv = [-1] * n
answer = []
components = n
while components > 1:
    for p in range(n):
        comp[p] = find(p)
    for nid in range(num_nodes - 1, -1, -1):
        if n_left[nid] < 0:
            c = comp[order[n_lo[nid]]]
            for j in range(n_lo[nid] + 1, n_hi[nid]):
                if comp[order[j]] != c:
                    c = -1
                    break
            node_comp[nid] = c
        else:
            a = node_comp[n_left[nid]]
            if a == node_comp[n_right[nid]]:
                node_comp[nid] = a
            else:
                node_comp[nid] = -1
    for c in range(n):
        cd[c] = INF
        cu[c] = -1
    for p in range(n):
        cp = comp[p]
        px = X[p]
        py = Y[p]
        st = [0]
        while st:
            nid = st.pop()
            if node_comp[nid] == cp:
                continue
            dx = 0
            if px < n_x0[nid]:
                dx = n_x0[nid] - px
            elif px > n_x1[nid]:
                dx = px - n_x1[nid]
            dy = 0
            if py < n_y0[nid]:
                dy = n_y0[nid] - py
            elif py > n_y1[nid]:
                dy = py - n_y1[nid]
            if dx * dx + dy * dy >= cd[cp]:
                continue
            if n_left[nid] < 0:
                for j in range(n_lo[nid], n_hi[nid]):
                    qq = order[j]
                    if comp[qq] == cp:
                        continue
                    ddx = X[qq] - px
                    ddy = Y[qq] - py
                    d = ddx * ddx + ddy * ddy
                    if d < cd[cp]:
                        cd[cp] = d
                        cu[cp] = p
                        cv[cp] = qq
            else:
                l = n_left[nid]
                r = n_right[nid]
                # 近いほうを、あとに積む（先に取り出す）
                pv = px
                if n_axis[nid] == 1:
                    pv = py
                if pv < n_split[nid]:
                    st.append(r)
                    st.append(l)
                else:
                    st.append(l)
                    st.append(r)
    for c in range(n):
        if cu[c] >= 0:
            u = find(cu[c])
            v = find(cv[c])
            if u != v:
                parent_set[u] = v
                answer.append(str(cu[c]) + " " + str(cv[c]))
                components -= 1
print("\n".join(answer))
