# competitive-verifier: PROBLEM https://judge.yosupo.jp/problem/static_range_lis_query
import sys

sys.setrecursionlimit(10000)

# 区間 [l, r) の最長増加部分列の長さ（LIS）を、順列 P について、何度も求める。
# 方法（Tiskin のシーウィード）: P と恒等置換の、部分文字列どうしの LCS を、1 つの置換行列 row で表す。
# 値を上下の半分に分け、それぞれの row を求めて、単位モンジュ行列の積（steady ant）で合わせる。
# 答え = (r - l) - #{ i >= l : row[i] < r }

NONE = -1


def inverse(p):
    n = len(p)
    q = [NONE] * n
    for i in range(n):
        if p[i] != NONE:
            q[p[i]] = i
    return q


def unit_monge_dmul(n, a, b):
    # 単位モンジュ行列の（min, +）積（steady ant）。a, b は、長さ n の置換。結果は、行ごとの列
    if n == 1:
        return [0]
    c_row = [0] * n
    c_col = [0] * n
    mid = n // 2
    for half in range(2):
        if half == 0:
            length = mid
        else:
            length = n - mid
        a_h = []
        a_m = []
        b_h = []
        b_m = []
        for i in range(n):
            x = a[i]
            if (x < mid) == (half == 0):
                a_h.append(x if half == 0 else x - mid)
                a_m.append(i)
            y = b[i]
            if (y < mid) == (half == 0):
                b_h.append(y if half == 0 else y - mid)
                b_m.append(i)
        c = unit_monge_dmul(length, a_h, b_h)
        for i in range(length):
            row = a_m[i]
            col = b_m[c[i]]
            c_row[row] = col
            c_col[col] = row
    row = n
    neg_delta = 0
    neg_col = 0
    pos_delta = 0
    pos_col = 0
    while row != 0:
        while pos_col != n:
            # pos を右へ 1 つ動かしてみる
            t_delta = pos_delta
            if b[pos_col] < mid:
                if c_col[pos_col] >= row:
                    t_delta += 1
            else:
                if c_col[pos_col] < row:
                    t_delta += 1
            if t_delta == 0:
                pos_delta = t_delta
                pos_col += 1
            else:
                break
        row -= 1
        # neg と pos を、上へ動かす
        if a[row] < mid:
            if c_row[row] >= neg_col:
                neg_delta -= 1
            if c_row[row] >= pos_col:
                pos_delta -= 1
        else:
            if c_row[row] < neg_col:
                neg_delta -= 1
            if c_row[row] < pos_col:
                pos_delta -= 1
        while neg_delta != 0:
            if b[neg_col] < mid:
                if c_col[neg_col] >= row:
                    neg_delta += 1
            else:
                if c_col[neg_col] < row:
                    neg_delta += 1
            neg_col += 1
        if neg_col > pos_col:
            c_row[row] = pos_col
    return c_row


def subunit_monge_dmul(a, b):
    # 部分置換（行ごとに、列が 1 つあるか、NONE）の、（min, +）積。
    # 置換に直して、unit_monge_dmul で積を求め、元の形に戻す。
    n = len(a)
    # a: 値のある行を、下に詰める。上には、使われていない列を、昇順に置く
    a_rows = [i for i in range(n) if a[i] != NONE]
    a_used = [False] * n
    for i in a_rows:
        a_used[a[i]] = True
    full_a = [j for j in range(n) if not a_used[j]] + [a[i] for i in a_rows]
    # b: 値のある列を、左に詰める。その列にある行を並べ、残りには、値のない行を、昇順に置く
    b_inv = inverse(b)
    b_cols = [j for j in range(n) if b_inv[j] != NONE]
    full_b = [b_inv[j] for j in b_cols] + [i for i in range(n) if b[i] == NONE]
    c = unit_monge_dmul(n, full_a, full_b)
    # 詰めた分を取り除いて、元の行と列に戻す
    result = [NONE] * n
    k = len(a_rows)
    for t in range(k):
        col = c[n - k + t]
        if col < len(b_cols):
            result[a_rows[t]] = b_cols[col]
    return result


def seaweed_doubling(p):
    n = len(p)
    if n == 1:
        return [NONE]
    mid = n // 2
    lo = []
    hi = []
    lo_map = []
    hi_map = []
    for i in range(n):
        e = p[i]
        if e < mid:
            lo.append(e)
            lo_map.append(i)
        else:
            hi.append(e - mid)
            hi_map.append(i)
    lo = seaweed_doubling(lo)
    hi = seaweed_doubling(hi)
    lo_pad = list(range(n))
    hi_pad = list(range(n))
    for i in range(mid):
        if lo[i] == NONE:
            lo_pad[lo_map[i]] = NONE
        else:
            lo_pad[lo_map[i]] = lo_map[lo[i]]
    for i in range(n - mid):
        if hi[i] == NONE:
            hi_pad[hi_map[i]] = NONE
        else:
            hi_pad[hi_map[i]] = hi_map[hi[i]]
    return subunit_monge_dmul(lo_pad, hi_pad)


data = sys.stdin.buffer.read().split()
n = int(data[0])
q = int(data[1])
perm = [int(data[2 + i]) for i in range(n)]
row = seaweed_doubling(perm)
for i in range(n):
    if row[i] == NONE:
        row[i] = n
# 区間 [l, r) の答え = (r - l) - #{ i >= l : row[i] < r }。l の降順に、row[i] を足していき、値で数える
qs = [[] for _ in range(n + 1)]
ql = [0] * q
qr = [0] * q
for k in range(q):
    ql[k] = int(data[2 + n + 2 * k])
    qr[k] = int(data[3 + n + 2 * k])
    qs[ql[k]].append(k)
tree = [0] * (n + 2)
ans = [0] * q
for l in range(n, -1, -1):
    if l < n:
        p = row[l] + 1
        while p <= n + 1:
            tree[p] += 1
            p += p & (-p)
    for k in qs[l]:
        r = qr[k]
        # row[i] < r の個数 = 値が 0 .. r-1 の個数
        s = 0
        p = r
        while p > 0:
            s += tree[p]
            p -= p & (-p)
        ans[k] = (r - l) - s
print("\n".join(map(str, ans)))
