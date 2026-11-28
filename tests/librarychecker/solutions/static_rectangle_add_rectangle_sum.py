# competitive-verifier: PROBLEM https://judge.yosupo.jp/problem/static_rectangle_add_rectangle_sum
import sys

input = sys.stdin.readline


from bisect import bisect_left

MOD = 998244353

n, q = map(int, input().split())
rects = []
for _ in range(n):
    l, d, r, u, wt = map(int, input().split())
    rects.append((l, d, r, u, wt))
queries = []
for _ in range(q):
    l, d, r, u = map(int, input().split())
    queries.append((l, d, r, u))

ys = sorted(set([d for _, d, _, _, _ in rects] + [u for _, _, _, u, _ in rects]))
m = len(ys)
# 各点 (y 座標) での、符号つきの重みの和を、4 種類の Fenwick 木で持つ
ta = [0] * (m + 1)
tb = [0] * (m + 1)
tc = [0] * (m + 1)
td = [0] * (m + 1)


def point_add(y, sign, wt, dax, dbx):
    i = bisect_left(ys, y) + 1
    sw = sign * wt % MOD
    va = sw * dax % MOD
    vb = sw * dbx % MOD
    vc = va * y % MOD
    vd = vb * y % MOD
    while i <= m:
        ta[i] = (ta[i] + va) % MOD
        tb[i] = (tb[i] + vb) % MOD
        tc[i] = (tc[i] + vc) % MOD
        td[i] = (td[i] + vd) % MOD
        i += i & -i


def below(y):
    # y 座標が y 未満の点の、4 つの和
    i = bisect_left(ys, y)
    sa = sb = sc = sd = 0
    while i > 0:
        sa += ta[i]
        sb += tb[i]
        sc += tc[i]
        sd += td[i]
        i -= i & -i
    return sa % MOD, sb % MOD, sc % MOD, sd % MOD


# 事象。x 座標の昇順で、長方形の追加（種類 0: l、種類 1: r）を先に、問い合わせ（種類 2）を後に処理する
events = []
for i, (l, d, r, u, wt) in enumerate(rects):
    events.append((l, 0, i, 0, 0))
    events.append((r, 1, i, 0, 0))
for i, (l, d, r, u) in enumerate(queries):
    # 長方形の和 = F(r, u) - F(l, u) - F(r, d) + F(l, d)
    events.append((l, 2, i, d, 1))
    events.append((l, 2, i, u, -1))
    events.append((r, 2, i, d, -1))
    events.append((r, 2, i, u, 1))
events.sort()

ans = [0] * q
for x, kind, i, y, sign in events:
    if kind == 0:
        l, d, r, u, wt = rects[i]
        # x の重みの関数が、(x - l) となる区間（活性）に入る
        point_add(d, 1, wt, 1, -l)
        point_add(u, -1, wt, 1, -l)
    elif kind == 1:
        l, d, r, u, wt = rects[i]
        # 活性を取り除き、(r - l) の定数に切り替える（係数の差は、a: -1、b: r）
        point_add(d, 1, wt, -1, r)
        point_add(u, -1, wt, -1, r)
    else:
        sa, sb, sc, sd = below(y)
        value = (x * y % MOD * sa + y * sb - x * sc - sd) % MOD
        ans[i] = (ans[i] + sign * value) % MOD
print("\n".join(map(str, ans)))
