# competitive-verifier: PROBLEM https://judge.yosupo.jp/problem/range_set_range_composite
import sys

input = sys.stdin.readline

MOD = 998244353

n, q = map(int, input().split())
fa = []
fb = []
for _ in range(n):
    x, y = map(int, input().split())
    fa.append(x)
    fb.append(y)

# 区間代入つきのセグメント木。節点の (ta, tb) は、区間の関数を、小さい添字から順に適用した合成
ta = [1] * (4 * n)
tb = [0] * (4 * n)
has_tag = [False] * (4 * n)
tag_c = [0] * (4 * n)
tag_d = [0] * (4 * n)


def power(c, d, k):
    # 関数 x -> c * x + d を、k 回合成した (a, b)
    ra, rb = 1, 0
    pa, pb = c, d
    while k > 0:
        if k & 1:
            # 先に適用した ra, rb のあとに、(pa, pb) を適用する
            ra, rb = pa * ra % MOD, (pa * rb + pb) % MOD
        pa, pb = pa * pa % MOD, (pa * pb + pb) % MOD
        k >>= 1
    return ra, rb


def build(node, l, r):
    if r - l == 1:
        ta[node] = fa[l]
        tb[node] = fb[l]
        return
    mid = (l + r) // 2
    build(2 * node, l, mid)
    build(2 * node + 1, mid, r)
    pull(node)


def pull(node):
    la, lb = ta[2 * node], tb[2 * node]
    ra, rb = ta[2 * node + 1], tb[2 * node + 1]
    ta[node] = ra * la % MOD
    tb[node] = (ra * lb + rb) % MOD


def apply(node, length, c, d):
    ta[node], tb[node] = power(c, d, length)
    has_tag[node] = True
    tag_c[node] = c
    tag_d[node] = d


def push(node, l, r):
    if has_tag[node]:
        mid = (l + r) // 2
        apply(2 * node, mid - l, tag_c[node], tag_d[node])
        apply(2 * node + 1, r - mid, tag_c[node], tag_d[node])
        has_tag[node] = False


def update(node, l, r, ql, qr, c, d):
    if qr <= l or r <= ql:
        return
    if ql <= l and r <= qr:
        apply(node, r - l, c, d)
        return
    push(node, l, r)
    mid = (l + r) // 2
    update(2 * node, l, mid, ql, qr, c, d)
    update(2 * node + 1, mid, r, ql, qr, c, d)
    pull(node)


def query(node, l, r, ql, qr):
    if qr <= l or r <= ql:
        return 1, 0
    if ql <= l and r <= qr:
        return ta[node], tb[node]
    push(node, l, r)
    mid = (l + r) // 2
    la, lb = query(2 * node, l, mid, ql, qr)
    ra, rb = query(2 * node + 1, mid, r, ql, qr)
    return ra * la % MOD, (ra * lb + rb) % MOD


build(1, 0, n)
out = []
for _ in range(q):
    t = input().split()
    if t[0] == "0":
        update(1, 0, n, int(t[1]), int(t[2]), int(t[3]), int(t[4]))
    else:
        a, b = query(1, 0, n, int(t[1]), int(t[2]))
        out.append((a * int(t[3]) + b) % MOD)
print("\n".join(map(str, out)))
