# competitive-verifier: PROBLEM https://judge.yosupo.jp/problem/incremental_minimum_spanning_forest
import sys

input = sys.stdin.readline

import sys

input = sys.stdin.readline
n, m = map(int, input().split())
total = n + m
ch0 = [0] * (total + 1)  # 左の子（番号は 1 始まり。0 は空）
ch1 = [0] * (total + 1)
par = [0] * (total + 1)
rev = [False] * (total + 1)
wt = [-1] * (total + 1)  # 頂点は -1、辺の節点は重み
best = list(range(total + 1))  # 部分木の中で、wt が最大の節点
wt[0] = -2
best[0] = 0


def is_root(x):
    p = par[x]
    return p == 0 or (ch0[p] != x and ch1[p] != x)


def update(x):
    b = x
    l = ch0[x]
    r = ch1[x]
    if wt[best[l]] > wt[b]:
        b = best[l]
    if wt[best[r]] > wt[b]:
        b = best[r]
    best[x] = b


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


stk = [0] * (total + 2)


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
    while y:
        splay(y)
        ch1[y] = last
        update(y)
        last = y
        y = par[y]
    splay(x)


def make_root(x):
    access(x)
    rev[x] = not rev[x]
    push(x)


def find_set(x):
    while dsu[x] != x:
        dsu[x] = dsu[dsu[x]]
        x = dsu[x]
    return x


dsu = list(range(n + 1))

out = []
for i in range(m):
    u, v, w = map(int, input().split())
    u += 1
    v += 1
    e = n + 1 + i
    wt[e] = w
    best[e] = e
    if u == v:
        out.append(i)
        continue
    ru = find_set(u)
    rv = find_set(v)
    if ru != rv:
        # 辺の節点 e は孤立しているので、u の子として直接つなぐ
        dsu[ru] = rv
        par[e] = u
        make_root(v)
        par[v] = e
        out.append(-1)
        continue
    make_root(u)
    access(v)
    f = best[v]
    if wt[f] > w:
        # 道の上で最大の辺 f を外して、辺 e を加える。f の左右の部分が、別の木になる
        splay(f)
        l = ch0[f]
        r = ch1[f]
        ch0[f] = 0
        ch1[f] = 0
        if l:
            par[l] = 0
        if r:
            par[r] = 0
        par[f] = 0
        update(f)
        par[e] = u
        make_root(v)
        par[v] = e
        out.append(f - n - 1)
    else:
        out.append(i)
print("\n".join(map(str, out)))
