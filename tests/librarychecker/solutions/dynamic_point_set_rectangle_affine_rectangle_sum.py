# competitive-verifier: PROBLEM https://judge.yosupo.jp/problem/dynamic_point_set_rectangle_affine_rectangle_sum
import sys

sys.setrecursionlimit(10000)
MOD = 998244353

data = sys.stdin.buffer.read().split()
n = int(data[0])
q = int(data[1])
pos = 2
px = []
py = []
pw = []
for i in range(n):
    px.append(int(data[pos]))
    py.append(int(data[pos + 1]))
    pw.append(int(data[pos + 2]) % MOD)
    pos += 3
init_count = n
qt = [0] * q
qv = []
for i in range(q):
    t = int(data[pos])
    qt[i] = t
    if t == 0:
        px.append(int(data[pos + 1]))
        py.append(int(data[pos + 2]))
        pw.append(int(data[pos + 3]) % MOD)
        qv.append((int(data[pos + 1]), int(data[pos + 2]), int(data[pos + 3])))
        pos += 4
    elif t == 1:
        qv.append((int(data[pos + 1]), int(data[pos + 2])))
        pos += 3
    elif t == 2:
        qv.append((int(data[pos + 1]), int(data[pos + 2]), int(data[pos + 3]), int(data[pos + 4])))
        pos += 5
    else:
        qv.append((int(data[pos + 1]), int(data[pos + 2]), int(data[pos + 3]), int(data[pos + 4]), int(data[pos + 5]), int(data[pos + 6])))
        pos += 7
total = len(px)

LEAF = 32
gx = max(px) - min(px)
gy = max(py) - min(py)
if gx == 0:
    gx = 1
if gy == 0:
    gy = 1
order = list(range(total))
n_left = []
n_right = []
n_parent = []
n_x0 = []
n_x1 = []
n_y0 = []
n_y1 = []
n_lo = []
n_hi = []
leaf_of = [0] * total
stack = [(0, total, -1, 0)]
while stack:
    lo, hi, parent, side = stack.pop()
    nid = len(n_left)
    n_left.append(-1)
    n_right.append(-1)
    n_parent.append(parent)
    n_lo.append(lo)
    n_hi.append(hi)
    x0 = px[order[lo]]
    x1 = x0
    y0 = py[order[lo]]
    y1 = y0
    for j in range(lo + 1, hi):
        p = order[j]
        if px[p] < x0:
            x0 = px[p]
        if px[p] > x1:
            x1 = px[p]
        if py[p] < y0:
            y0 = py[p]
        if py[p] > y1:
            y1 = py[p]
    n_x0.append(x0)
    n_x1.append(x1)
    n_y0.append(y0)
    n_y1.append(y1)
    if parent >= 0:
        if side == 0:
            n_left[parent] = nid
        else:
            n_right[parent] = nid
    if hi - lo <= LEAF:
        for j in range(lo, hi):
            leaf_of[order[j]] = nid
    else:
        # 全体の範囲に対して、広いほうの軸で分ける（x と y の範囲が大きく違っても、箱が細長くならないようにする）
        if (x1 - x0) * gy >= (y1 - y0) * gx:
            keys = [(px[order[j]], order[j]) for j in range(lo, hi)]
        else:
            keys = [(py[order[j]], order[j]) for j in range(lo, hi)]
        keys.sort()
        for j in range(lo, hi):
            order[j] = keys[j - lo][1]
        mid = (lo + hi) // 2
        stack.append((mid, hi, nid, 1))
        stack.append((lo, mid, nid, 0))
num_nodes = len(n_left)

# 葉の中の点が、メモリ上で連続するように、k-d 木の順（order の順）に並べ替えた配列を使う
kx = [px[order[j]] for j in range(total)]
ky = [py[order[j]] for j in range(total)]
kw = [pw[order[j]] for j in range(total)]
pos_of = [0] * total
for j in range(total):
    pos_of[order[j]] = j
active = [False] * total  # k-d 順の位置ごと
s_sum = [0] * num_nodes
s_cnt = [0] * num_nodes
t_a = [1] * num_nodes
t_b = [0] * num_nodes


def apply_tag(x, a, b):
    s_sum[x] = (a * s_sum[x] + b * s_cnt[x]) % MOD
    t_a[x] = a * t_a[x] % MOD
    t_b[x] = (a * t_b[x] + b) % MOD


def push(x):
    if t_a[x] != 1 or t_b[x] != 0:
        a = t_a[x]
        b = t_b[x]
        if n_left[x] >= 0:
            apply_tag(n_left[x], a, b)
            apply_tag(n_right[x], a, b)
        else:
            for j in range(n_lo[x], n_hi[x]):
                kw[j] = (a * kw[j] + b) % MOD
        t_a[x] = 1
        t_b[x] = 0


def pull(x):
    if n_left[x] >= 0:
        l = n_left[x]
        r = n_right[x]
        s_sum[x] = (s_sum[l] + s_sum[r]) % MOD
        s_cnt[x] = s_cnt[l] + s_cnt[r]
    else:
        sm = 0
        c = 0
        for j in range(n_lo[x], n_hi[x]):
            if active[j]:
                sm += kw[j]
                c += 1
        s_sum[x] = sm % MOD
        s_cnt[x] = c


for i in range(init_count):
    active[pos_of[i]] = True
for x in range(num_nodes - 1, -1, -1):
    pull(x)


def set_point(i, w):
    leaf = leaf_of[i]
    path = []
    x = leaf
    while x != -1:
        path.append(x)
        x = n_parent[x]
    for k in range(len(path) - 1, -1, -1):
        push(path[k])
    kw[pos_of[i]] = w
    active[pos_of[i]] = True
    for k in range(len(path)):
        pull(path[k])


def rect_update(x, l, d, r, u, a, b):
    if n_x1[x] < l or n_x0[x] >= r or n_y1[x] < d or n_y0[x] >= u:
        return
    if n_x0[x] >= l and n_x1[x] < r and n_y0[x] >= d and n_y1[x] < u:
        apply_tag(x, a, b)
        return
    push(x)
    if n_left[x] >= 0:
        rect_update(n_left[x], l, d, r, u, a, b)
        rect_update(n_right[x], l, d, r, u, a, b)
    else:
        for j in range(n_lo[x], n_hi[x]):
            if kx[j] >= l and kx[j] < r and ky[j] >= d and ky[j] < u:
                kw[j] = (a * kw[j] + b) % MOD
    pull(x)


def rect_query(x, l, d, r, u):
    if n_x1[x] < l or n_x0[x] >= r or n_y1[x] < d or n_y0[x] >= u:
        return 0
    if n_x0[x] >= l and n_x1[x] < r and n_y0[x] >= d and n_y1[x] < u:
        return s_sum[x]
    push(x)
    if n_left[x] >= 0:
        return (rect_query(n_left[x], l, d, r, u) + rect_query(n_right[x], l, d, r, u)) % MOD
    sm = 0
    for j in range(n_lo[x], n_hi[x]):
        if active[j] and kx[j] >= l and kx[j] < r and ky[j] >= d and ky[j] < u:
            sm += kw[j]
    return sm % MOD


out = []
next_point = init_count
for i in range(q):
    t = qt[i]
    v = qv[i]
    if t == 0:
        set_point(next_point, v[2] % MOD)
        next_point += 1
    elif t == 1:
        set_point(v[0], v[1] % MOD)
    elif t == 2:
        out.append(rect_query(0, v[0], v[1], v[2], v[3]))
    else:
        rect_update(0, v[0], v[1], v[2], v[3], v[4] % MOD, v[5] % MOD)
print("\n".join(map(str, out)))
