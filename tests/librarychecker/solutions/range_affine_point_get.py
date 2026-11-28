# competitive-verifier: PROBLEM https://judge.yosupo.jp/problem/range_affine_point_get
import sys

input = sys.stdin.readline

MOD = 998244353

n, q = map(int, input().split())
a = list(map(int, input().split()))

# 各頂点が、アフィン変換 x -> mul * x + add を、遅延として持つ。点の値は、葉まで押し下げながら求める
size = 1
while size < n:
    size *= 2
mul = [1] * (2 * size)
add = [0] * (2 * size)


def push(node):
    if mul[node] != 1 or add[node] != 0:
        for child in (2 * node, 2 * node + 1):
            mul[child] = mul[child] * mul[node] % MOD
            add[child] = (add[child] * mul[node] + add[node]) % MOD
        mul[node] = 1
        add[node] = 0


def update(node, l, r, ql, qr, b, c):
    if qr <= l or r <= ql:
        return
    if ql <= l and r <= qr:
        mul[node] = mul[node] * b % MOD
        add[node] = (add[node] * b + c) % MOD
        return
    push(node)
    mid = (l + r) // 2
    update(2 * node, l, mid, ql, qr, b, c)
    update(2 * node + 1, mid, r, ql, qr, b, c)


out = []
for _ in range(q):
    t = input().split()
    if t[0] == "0":
        update(1, 0, size, int(t[1]), int(t[2]), int(t[3]), int(t[4]))
    else:
        p = int(t[1])
        node = 1
        l = 0
        r = size
        while r - l > 1:
            push(node)
            mid = (l + r) // 2
            if p < mid:
                node = 2 * node
                r = mid
            else:
                node = 2 * node + 1
                l = mid
        out.append((mul[node] * a[p] + add[node]) % MOD)
print("\n".join(map(str, out)))
