# competitive-verifier: PROBLEM https://judge.yosupo.jp/problem/general_weighted_matching
import sys

sys.setrecursionlimit(10000)
data = sys.stdin.buffer.read().split()
n = int(data[0])
m = int(data[1])
INF = 1 << 60
size = 2 * n + 2
# 辺 g[u][v] = (eu, ev, w)。w > 0 なら、辺がある。頂点は 1 始まり（1..n は元の頂点、n+1.. は花）
gu = [[0] * size for _ in range(size)]
gv = [[0] * size for _ in range(size)]
gw = [[0] * size for _ in range(size)]
for u in range(1, n + 1):
    for v in range(1, n + 1):
        gu[u][v] = u
        gv[u][v] = v
w_max = 0
for i in range(m):
    u = int(data[2 + 3 * i]) + 1
    v = int(data[3 + 3 * i]) + 1
    w = int(data[4 + 3 * i])
    gw[u][v] = w
    gw[v][u] = w
    if w > w_max:
        w_max = w

lab = [0] * size
match = [0] * size
slack = [0] * size
st = [0] * size
pa = [0] * size
flower_from = [[0] * (n + 1) for _ in range(size)]
S = [0] * size
vis = [0] * size
flower = [[] for _ in range(size)]
queue = []
q_head = 0
n_x = n
timer = 0


def dist(a, b):
    eu = gu[a][b]
    ev = gv[a][b]
    return lab[eu] + lab[ev] - gw[eu][ev] * 2


def update_slack(u, x):
    if slack[x] == 0 or dist(u, x) < dist(slack[x], x):
        slack[x] = u


def set_slack(x):
    slack[x] = 0
    for u in range(1, n + 1):
        if gw[u][x] > 0 and st[u] != x and S[st[u]] == 0:
            update_slack(u, x)


def q_push(x):
    if x <= n:
        queue.append(x)
    else:
        for y in flower[x]:
            q_push(y)


def set_st(x, b):
    st[x] = b
    if x > n:
        for y in flower[x]:
            set_st(y, b)


def get_pr(b, xr):
    pr = flower[b].index(xr)
    if pr % 2 == 1:
        # 花の並びを、先頭以外、逆にする
        tail = flower[b][1:]
        tail.reverse()
        flower[b] = [flower[b][0]] + tail
        return len(flower[b]) - pr
    return pr


def set_match(u, v):
    match[u] = gv[u][v]
    if u > n:
        eu = gu[u][v]
        xr = flower_from[u][eu]
        pr = get_pr(u, xr)
        for i in range(pr):
            set_match(flower[u][i], flower[u][i ^ 1])
        set_match(xr, v)
        flower[u] = flower[u][pr:] + flower[u][:pr]


def augment(u, v):
    while True:
        xnv = st[match[u]]
        set_match(u, v)
        if xnv == 0:
            return
        set_match(xnv, st[pa[xnv]])
        u = st[pa[xnv]]
        v = xnv


def get_lca(u, v):
    global timer
    timer += 1
    while u != 0 or v != 0:
        if u != 0:
            if vis[u] == timer:
                return u
            vis[u] = timer
            u = st[match[u]]
            if u != 0:
                u = st[pa[u]]
        u, v = v, u
    return 0


def add_blossom(u, lca, v):
    global n_x
    b = n + 1
    while b <= n_x and st[b] != 0:
        b += 1
    if b > n_x:
        n_x += 1
    lab[b] = 0
    S[b] = 0
    match[b] = match[lca]
    flower[b] = [lca]
    x = u
    while x != lca:
        flower[b].append(x)
        y = st[match[x]]
        flower[b].append(y)
        q_push(y)
        x = st[pa[y]]
    tail = flower[b][1:]
    tail.reverse()
    flower[b] = [flower[b][0]] + tail
    x = v
    while x != lca:
        flower[b].append(x)
        y = st[match[x]]
        flower[b].append(y)
        q_push(y)
        x = st[pa[y]]
    set_st(b, b)
    for x in range(1, n_x + 1):
        gw[b][x] = 0
        gw[x][b] = 0
    for x in range(1, n + 1):
        flower_from[b][x] = 0
    for xs in flower[b]:
        for x in range(1, n_x + 1):
            if gw[b][x] == 0 or dist(xs, x) < dist(b, x):
                gu[b][x] = gu[xs][x]
                gv[b][x] = gv[xs][x]
                gw[b][x] = gw[xs][x]
                gu[x][b] = gu[x][xs]
                gv[x][b] = gv[x][xs]
                gw[x][b] = gw[x][xs]
        for x in range(1, n + 1):
            if flower_from[xs][x] != 0:
                flower_from[b][x] = xs
    set_slack(b)


def expand_blossom(b):
    for y in flower[b]:
        set_st(y, y)
    xr = flower_from[b][gu[b][pa[b]]]
    pr = get_pr(b, xr)
    i = 0
    while i < pr:
        xs = flower[b][i]
        xns = flower[b][i + 1]
        pa[xs] = gu[xns][xs]
        S[xs] = 1
        S[xns] = 0
        slack[xs] = 0
        set_slack(xns)
        q_push(xns)
        i += 2
    S[xr] = 1
    pa[xr] = pa[b]
    for i in range(pr + 1, len(flower[b])):
        xs = flower[b][i]
        S[xs] = -1
        set_slack(xs)
    st[b] = 0


def on_found_edge(eu_, ev_):
    u = st[eu_]
    v = st[ev_]
    if S[v] == -1:
        pa[v] = eu_
        S[v] = 1
        nu = st[match[v]]
        slack[v] = 0
        slack[nu] = 0
        S[nu] = 0
        q_push(nu)
    elif S[v] == 0:
        lca = get_lca(u, v)
        if lca == 0:
            augment(u, v)
            augment(v, u)
            return True
        add_blossom(u, lca, v)
    return False


def matching():
    global queue, q_head
    for x in range(1, n_x + 1):
        S[x] = -1
        slack[x] = 0
    queue = []
    q_head = 0
    for x in range(1, n_x + 1):
        if st[x] == x and match[x] == 0:
            pa[x] = 0
            S[x] = 0
            q_push(x)
    if len(queue) == 0:
        return False
    while True:
        while q_head < len(queue):
            u = queue[q_head]
            q_head += 1
            if S[st[u]] == 1:
                continue
            for v in range(1, n + 1):
                if gw[u][v] > 0 and st[u] != st[v]:
                    if dist(u, v) == 0:
                        if on_found_edge(gu[u][v], gv[u][v]):
                            return True
                    else:
                        update_slack(u, st[v])
        d = INF
        for b in range(n + 1, n_x + 1):
            if st[b] == b and S[b] == 1:
                if lab[b] // 2 < d:
                    d = lab[b] // 2
        for x in range(1, n_x + 1):
            if st[x] == x and slack[x] != 0:
                if S[x] == -1:
                    dd = dist(slack[x], x)
                    if dd < d:
                        d = dd
                elif S[x] == 0:
                    dd = dist(slack[x], x) // 2
                    if dd < d:
                        d = dd
        for u in range(1, n + 1):
            if S[st[u]] == 0:
                if lab[u] <= d:
                    return False
                lab[u] -= d
            elif S[st[u]] == 1:
                lab[u] += d
        for b in range(n + 1, n_x + 1):
            if st[b] == b:
                if S[st[b]] == 0:
                    lab[b] += d * 2
                elif S[st[b]] == 1:
                    lab[b] -= d * 2
        queue = []
        q_head = 0
        for x in range(1, n_x + 1):
            if st[x] == x and slack[x] != 0 and st[slack[x]] != x and dist(slack[x], x) == 0:
                if on_found_edge(gu[slack[x]][x], gv[slack[x]][x]):
                    return True
        for b in range(n + 1, n_x + 1):
            if st[b] == b and S[b] == 1 and lab[b] == 0:
                expand_blossom(b)


for u in range(0, n + 1):
    st[u] = u
    flower[u] = []
for u in range(1, n + 1):
    for v in range(1, n + 1):
        flower_from[u][v] = u if u == v else 0
for u in range(1, n + 1):
    lab[u] = w_max
while matching():
    pass
total = 0
pairs = []
for u in range(1, n + 1):
    if match[u] != 0 and match[u] < u:
        total += gw[u][match[u]]
        pairs.append(str(match[u] - 1) + " " + str(u - 1))
print(len(pairs), total)
if len(pairs) > 0:
    print("\n".join(pairs))
