# competitive-verifier: PROBLEM https://judge.yosupo.jp/problem/point_set_tree_path_composite_sum
import sys

MOD = 998244353

data = sys.stdin.buffer.read().split()
pos = 0
n = int(data[0])
q = int(data[1])
pos = 2
size = 2 * n + 1
# 頂点は 1..n、辺の節点は n+1..2n-1（辺 e は n+1+e）
av = [0] * size
eb = [0] * size
ec = [0] * size
for i in range(n):
    av[i + 1] = int(data[pos])
    pos += 1
adj = [[] for _ in range(n + 1)]
for e in range(n - 1):
    u = int(data[pos]) + 1
    v = int(data[pos + 1]) + 1
    eb[n + 1 + e] = int(data[pos + 2])
    ec[n + 1 + e] = int(data[pos + 3])
    pos += 4
    adj[u].append((v, n + 1 + e))
    adj[v].append((u, n + 1 + e))

ch0 = [0] * size
ch1 = [0] * size
par = [0] * size
rev = [False] * size
vg = [0] * size  # 仮の子（優先でない子）の寄与の和
vs = [0] * size
# 前向きの積 (p, q, r, s) と、後ろ向きの積
fp = [0] * size
fq = [0] * size
fr = [0] * size
fs = [0] * size
bp = [0] * size
bq = [0] * size
br = [0] * size
bs = [0] * size


def update(x):
    # 節点 x 自身の行列 (p, q, r, s)
    if x <= n:
        p = 1
        qq = 0
        r = (av[x] + vg[x]) % MOD
        s = 1 + vs[x]
    else:
        p = eb[x]
        qq = ec[x]
        r = (eb[x] * vg[x] + ec[x] * vs[x]) % MOD
        s = vs[x]
    l = ch0[x]
    rr = ch1[x]
    # 前向き: 左 · 自分 · 右
    a1 = p
    a2 = qq
    a3 = r
    a4 = s
    b1 = p
    b2 = qq
    b3 = r
    b4 = s
    if l:
        # 前向きでは、左を左から掛ける。後ろ向きでは、左を右から掛ける
        a3 = (fp[l] * a3 + fq[l] * a4 + fr[l]) % MOD
        a2 = (fp[l] * a2 + fq[l]) % MOD
        a1 = fp[l] * a1 % MOD
        a4 = fs[l] + a4
        b3 = (b1 * br[l] + b2 * bs[l] + b3) % MOD
        b2 = (b1 * bq[l] + b2) % MOD
        b1 = b1 * bp[l] % MOD
        b4 = b4 + bs[l]
    if rr:
        a3 = (a1 * fr[rr] + a2 * fs[rr] + a3) % MOD
        a2 = (a1 * fq[rr] + a2) % MOD
        a1 = a1 * fp[rr] % MOD
        a4 = a4 + fs[rr]
        b3 = (bp[rr] * b3 + bq[rr] * b4 + br[rr]) % MOD
        b2 = (bp[rr] * b2 + bq[rr]) % MOD
        b1 = bp[rr] * b1 % MOD
        b4 = bs[rr] + b4
    fp[x] = a1
    fq[x] = a2
    fr[x] = a3
    fs[x] = a4
    bp[x] = b1
    bq[x] = b2
    br[x] = b3
    bs[x] = b4


def apply_rev(x):
    fp[x], bp[x] = bp[x], fp[x]
    fq[x], bq[x] = bq[x], fq[x]
    fr[x], br[x] = br[x], fr[x]
    fs[x], bs[x] = bs[x], fs[x]
    rev[x] = not rev[x]


def push(x):
    if rev[x]:
        l = ch0[x]
        r = ch1[x]
        ch0[x] = r
        ch1[x] = l
        if l:
            apply_rev(l)
        if r:
            apply_rev(r)
        rev[x] = False


def rotate(x):
    p = par[x]
    g = par[p]
    if g != 0 and (ch0[g] == p or ch1[g] == p):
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


def splay(x):
    sp = 0
    stk[0] = x
    y = x
    while True:
        p = par[y]
        if p == 0 or (ch0[p] != y and ch1[p] != y):
            break
        y = p
        sp += 1
        stk[sp] = y
    while sp >= 0:
        push(stk[sp])
        sp -= 1
    while True:
        p = par[x]
        if p == 0 or (ch0[p] != x and ch1[p] != x):
            break
        g = par[p]
        if g != 0 and (ch0[g] == p or ch1[g] == p):
            if (ch0[g] == p) == (ch0[p] == x):
                rotate(p)
            else:
                rotate(x)
        rotate(x)


def access(x):
    last = 0
    y = x
    while y:
        splay(y)
        r = ch1[y]
        if r:
            vg[y] = (vg[y] + fr[r]) % MOD
            vs[y] += fs[r]
        if last:
            vg[y] = (vg[y] - fr[last]) % MOD
            vs[y] -= fs[last]
        ch1[y] = last
        update(y)
        last = y
        y = par[y]
    splay(x)


# 頂点 1 を根として、初期の構造を作る（すべての子が、仮の子）
parent_of = [0] * (n + 1)
parent_edge = [0] * (n + 1)
order = [1]
seen = [False] * (n + 1)
seen[1] = True
for x in order:
    for w, e in adj[x]:
        if not seen[w]:
            seen[w] = True
            parent_of[w] = x
            parent_edge[w] = e
            order.append(w)
for x in reversed(order):
    update(x)
    if x != 1:
        e = parent_edge[x]
        par[x] = e
        vg[e] = fr[x]
        vs[e] = fs[x]
        update(e)
        p = parent_of[x]
        par[e] = p
        vg[p] = (vg[p] + fr[e]) % MOD
        vs[p] += fs[e]

out = []
for _ in range(q):
    t = int(data[pos])
    if t == 0:
        w = int(data[pos + 1]) + 1
        x = int(data[pos + 2])
        r = int(data[pos + 3]) + 1
        pos += 4
        access(w)
        av[w] = x
        update(w)
    else:
        e = n + 1 + int(data[pos + 1])
        y = int(data[pos + 2])
        z = int(data[pos + 3])
        r = int(data[pos + 4]) + 1
        pos += 5
        access(e)
        eb[e] = y
        ec[e] = z
        update(e)
    access(r)
    apply_rev(r)
    out.append(fr[r])
print("\n".join(map(str, out)))
