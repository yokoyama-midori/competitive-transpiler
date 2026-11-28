# competitive-verifier: PROBLEM https://judge.yosupo.jp/problem/dynamic_tree_subtree_add_subtree_sum
import sys

data = sys.stdin.buffer.read().split()
n = int(data[0])
q = int(data[1])
pos = 2
size = n + 1
val = [0] * size
for i in range(n):
    val[i + 1] = int(data[pos])
    pos += 1
adj = [[] for _ in range(n + 1)]
for _ in range(n - 1):
    u = int(data[pos]) + 1
    v = int(data[pos + 1]) + 1
    pos += 2
    adj[u].append(v)
    adj[v].append(u)

ch0 = [0] * size
ch1 = [0] * size
par = [0] * size
rev = [False] * size
tot = [1] * size  # 仮の子も含めた、部分木の頂点数
tot[0] = 0
total = [0] * size  # 同じく、値の和
vsz = [0] * size  # 仮の子の頂点数の和
vsum = [0] * size  # 仮の子の値の和
lz = [0] * size  # 優先の子（スプレー木の子）へ、まだ渡していない加算
vadd = [0] * size  # この節点の部分木全体に、これまでに加えた量の合計（仮の子が、遅れて受け取る）
snap = [0] * size  # 仮の子の根が、親の vadd のどこまでを受け取ったか


def update(x):
    l = ch0[x]
    r = ch1[x]
    tot[x] = 1 + tot[l] + tot[r] + vsz[x]
    total[x] = val[x] + total[l] + total[r] + vsum[x]


def apply_add(x, d):
    val[x] += d
    total[x] += d * tot[x]
    vsum[x] += d * vsz[x]
    lz[x] += d
    vadd[x] += d


def push(x):
    if rev[x]:
        l = ch0[x]
        r = ch1[x]
        ch0[x] = r
        ch1[x] = l
        if l:
            rev[l] = not rev[l]
        if r:
            rev[r] = not rev[r]
        rev[x] = False
    d = lz[x]
    if d != 0:
        if ch0[x]:
            apply_add(ch0[x], d)
        if ch1[x]:
            apply_add(ch1[x], d)
        lz[x] = 0


def is_root(x):
    p = par[x]
    return p == 0 or (ch0[p] != x and ch1[p] != x)


def rotate(x):
    p = par[x]
    g = par[p]
    if is_root(p):
        snap[x] = snap[p]  # 仮の子の根が、p から x に代わる
    else:
        if ch0[g] == p:
            ch0[g] = x
        else:
            ch1[g] = x
    par[x] = g
    if ch0[p] == x:
        c = ch1[x]
        ch0[p] = c
        if c:
            par[c] = p
        ch1[x] = p
    else:
        c = ch0[x]
        ch1[p] = c
        if c:
            par[c] = p
        ch0[x] = p
    par[p] = x
    update(p)
    update(x)


stk = [0] * (size + 1)


def push_path(y, a):
    # スプレー木の根 a から y までの節点に、上から順に、タグを渡す
    sp = 0
    z = y
    stk[0] = z
    while z != a:
        z = par[z]
        sp += 1
        stk[sp] = z
    while sp >= 0:
        push(stk[sp])
        sp -= 1


def splay(x):
    a = x
    while not is_root(a):
        a = par[a]
    push_path(x, a)
    while not is_root(x):
        p = par[x]
        if not is_root(p):
            g = par[p]
            if (ch0[g] == p) == (ch0[p] == x):
                rotate(p)
            else:
                rotate(x)
        rotate(x)


def sync_chain(x):
    # x から根までの、すべてのスプレー木で、遅れているタグを、上から順に渡す
    starts = [x]
    roots = []
    while True:
        a = starts[-1]
        while not is_root(a):
            a = par[a]
        roots.append(a)
        p = par[a]
        if p == 0:
            break
        starts.append(p)
    k = len(starts) - 1
    while k >= 0:
        if k < len(starts) - 1:
            y = starts[k + 1]
            w = roots[k]
            d = vadd[y] - snap[w]
            if d != 0:
                apply_add(w, d)
            snap[w] = vadd[y]
        push_path(starts[k], roots[k])
        k -= 1


def access(x):
    sync_chain(x)
    last = 0
    y = x
    while y:
        splay(y)
        r = ch1[y]
        if r:
            vsum[y] += total[r]
            vsz[y] += tot[r]
            snap[r] = vadd[y]
        if last:
            vsum[y] -= total[last]
            vsz[y] -= tot[last]
        ch1[y] = last
        update(y)
        last = y
        y = par[y]
    splay(x)


def make_root(x):
    access(x)
    rev[x] = not rev[x]
    push(x)


# 頂点 1 を根として、初期の構造を作る（すべての子が、仮の子）
parent_of = [0] * size
order = [1]
seen = [False] * size
seen[1] = True
for x in order:
    for w in adj[x]:
        if not seen[w]:
            seen[w] = True
            parent_of[w] = x
            order.append(w)
for x in reversed(order):
    update(x)
    p = parent_of[x]
    if p != 0:
        par[x] = p
        vsum[p] += total[x]
        vsz[p] += tot[x]

out = []
for _ in range(q):
    t = int(data[pos])
    if t == 0:
        u = int(data[pos + 1]) + 1
        v = int(data[pos + 2]) + 1
        w = int(data[pos + 3]) + 1
        x = int(data[pos + 4]) + 1
        pos += 5
        # 辺 (u, v) を切る
        make_root(u)
        access(v)
        ch0[v] = 0
        par[u] = 0
        update(v)
        # 辺 (w, x) をつなぐ
        make_root(w)
        access(x)
        par[w] = x
        vsum[x] += total[w]
        vsz[x] += tot[w]
        snap[w] = vadd[x]
        update(x)
    elif t == 1:
        v = int(data[pos + 1]) + 1
        p = int(data[pos + 2]) + 1
        x = int(data[pos + 3])
        pos += 4
        make_root(p)
        access(v)
        val[v] += x
        vsum[v] += x * vsz[v]
        vadd[v] += x
        update(v)
    else:
        v = int(data[pos + 1]) + 1
        p = int(data[pos + 2]) + 1
        pos += 3
        make_root(p)
        access(v)
        out.append(val[v] + vsum[v])
print("\n".join(map(str, out)))
