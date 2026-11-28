# competitive-verifier: PROBLEM https://judge.yosupo.jp/problem/dynamic_tree_vertex_set_path_composite
import sys

input = sys.stdin.readline

MOD = 998244353

n, q = map(int, input().split())
fa = [1]
fb = [0]
for _ in range(n):
    x, y = map(int, input().split())
    fa.append(x)
    fb.append(y)

ch0 = [0] * (n + 1)
ch1 = [0] * (n + 1)
par = [0] * (n + 1)
rev = [False] * (n + 1)
# 集約: 順方向（中順で、左から順に適用）と、逆方向（右から順に適用）の合成 (a, b)
fwd_a = fa[:]
fwd_b = fb[:]
bwd_a = fa[:]
bwd_b = fb[:]


def is_root(x):
    p = par[x]
    return p == 0 or (ch0[p] != x and ch1[p] != x)


def push(x):
    if rev[x]:
        ch0[x], ch1[x] = ch1[x], ch0[x]
        for c in (ch0[x], ch1[x]):
            if c != 0:
                rev[c] = not rev[c]
                fwd_a[c], bwd_a[c] = bwd_a[c], fwd_a[c]
                fwd_b[c], bwd_b[c] = bwd_b[c], fwd_b[c]
        rev[x] = False


def update(x):
    l = ch0[x]
    r = ch1[x]
    # 順方向: l の部分、x、r の部分の順に適用する
    a1, b1 = fwd_a[l], fwd_b[l]
    a2 = fa[x] * a1 % MOD
    b2 = (fa[x] * b1 + fb[x]) % MOD
    fwd_a[x] = fwd_a[r] * a2 % MOD
    fwd_b[x] = (fwd_a[r] * b2 + fwd_b[r]) % MOD
    # 逆方向: r の部分（逆順）、x、l の部分（逆順）の順に適用する
    a1, b1 = bwd_a[r], bwd_b[r]
    a2 = fa[x] * a1 % MOD
    b2 = (fa[x] * b1 + fb[x]) % MOD
    bwd_a[x] = bwd_a[l] * a2 % MOD
    bwd_b[x] = (bwd_a[l] * b2 + bwd_b[l]) % MOD


def rotate(x):
    p = par[x]
    g = par[p]
    if not is_root(p):
        if ch0[g] == p:
            ch0[g] = x
        else:
            ch1[g] = x
    par[x] = g
    if ch0[p] == x:
        ch0[p] = ch1[x]
        if ch1[x] != 0:
            par[ch1[x]] = p
        ch1[x] = p
    else:
        ch1[p] = ch0[x]
        if ch0[x] != 0:
            par[ch0[x]] = p
        ch0[x] = p
    par[p] = x
    update(p)
    update(x)


def splay(x):
    stack = [x]
    y = x
    while not is_root(y):
        y = par[y]
        stack.append(y)
    for z in reversed(stack):
        push(z)
    while not is_root(x):
        p = par[x]
        if not is_root(p):
            g = par[p]
            if (ch0[g] == p) == (ch0[p] == x):
                rotate(p)
            else:
                rotate(x)
        rotate(x)


def access(x):
    last = 0
    y = x
    while y != 0:
        splay(y)
        ch1[y] = last
        update(y)
        last = y
        y = par[y]
    splay(x)


def make_root(x):
    access(x)
    rev[x] = not rev[x]
    fwd_a[x], bwd_a[x] = bwd_a[x], fwd_a[x]
    fwd_b[x], bwd_b[x] = bwd_b[x], fwd_b[x]
    push(x)


def link(u, v):
    make_root(u)
    par[u] = v


def cut(u, v):
    make_root(u)
    access(v)
    ch0[v] = 0
    par[u] = 0
    update(v)


for _ in range(n - 1):
    u, v = map(int, input().split())
    link(u + 1, v + 1)

out = []
for _ in range(q):
    t = input().split()
    if t[0] == "0":
        cut(int(t[1]) + 1, int(t[2]) + 1)
        link(int(t[3]) + 1, int(t[4]) + 1)
    elif t[0] == "1":
        p = int(t[1]) + 1
        access(p)
        fa[p] = int(t[2])
        fb[p] = int(t[3])
        update(p)
    else:
        u = int(t[1]) + 1
        v = int(t[2]) + 1
        x = int(t[3])
        make_root(u)
        access(v)
        out.append((fwd_a[v] * x + fwd_b[v]) % MOD)
print("\n".join(map(str, out)))
