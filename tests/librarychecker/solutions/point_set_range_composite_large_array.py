# competitive-verifier: PROBLEM https://judge.yosupo.jp/problem/point_set_range_composite_large_array
import sys

input = sys.stdin.readline

MOD = 998244353

n, q = map(int, input().split())

# 動的セグメント木。節点 0 は「存在しない節点」で、恒等関数を表す。区間 [0, size) の根は、節点 1
size = 1
while size < n:
    size *= 2
left = [0, 0]
right = [0, 0]
fa = [1, 1]
fb = [0, 0]


def update(p, c, d):
    path = []
    node = 1
    lo = 0
    hi = size
    while hi - lo > 1:
        path.append(node)
        mid = (lo + hi) // 2
        if p < mid:
            if left[node] == 0:
                left[node] = len(fa)
                left.append(0)
                right.append(0)
                fa.append(1)
                fb.append(0)
            node = left[node]
            hi = mid
        else:
            if right[node] == 0:
                right[node] = len(fa)
                left.append(0)
                right.append(0)
                fa.append(1)
                fb.append(0)
            node = right[node]
            lo = mid
    fa[node] = c
    fb[node] = d
    for v in reversed(path):
        l = left[v]
        r = right[v]
        # 左の関数を先に適用する
        fa[v] = fa[r] * fa[l] % MOD
        fb[v] = (fa[r] * fb[l] + fb[r]) % MOD


def query(node, lo, hi, ql, qr):
    # 区間 [ql, qr) と、節点の区間 [lo, hi) が交わる部分の合成関数 (a, b)
    if node == 0 or qr <= lo or hi <= ql:
        return 1, 0
    if ql <= lo and hi <= qr:
        return fa[node], fb[node]
    mid = (lo + hi) // 2
    la, lb = query(left[node], lo, mid, ql, qr)
    ra, rb = query(right[node], mid, hi, ql, qr)
    return ra * la % MOD, (ra * lb + rb) % MOD


# 節点 1 を根として作る
out = []
for _ in range(q):
    t = input().split()
    if t[0] == "0":
        update(int(t[1]), int(t[2]), int(t[3]))
    else:
        a, b = query(1, 0, size, int(t[1]), int(t[2]))
        out.append((a * int(t[3]) + b) % MOD)
print("\n".join(map(str, out)))
