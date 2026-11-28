# competitive-verifier: PROBLEM https://judge.yosupo.jp/problem/range_affine_range_sum
import sys

input = sys.stdin.readline

MOD = 998244353

n, q = map(int, input().split())
a = list(map(int, input().split()))

total = [0] * (4 * n)
mul = [1] * (4 * n)
add = [0] * (4 * n)


def build(node, l, r):
    if r - l == 1:
        total[node] = a[l]
        return
    mid = (l + r) // 2
    build(2 * node, l, mid)
    build(2 * node + 1, mid, r)
    total[node] = (total[2 * node] + total[2 * node + 1]) % MOD


def apply(node, length, b, c):
    total[node] = (b * total[node] + c * length) % MOD
    mul[node] = mul[node] * b % MOD
    add[node] = (add[node] * b + c) % MOD


def push(node, l, r):
    if mul[node] != 1 or add[node] != 0:
        mid = (l + r) // 2
        apply(2 * node, mid - l, mul[node], add[node])
        apply(2 * node + 1, r - mid, mul[node], add[node])
        mul[node] = 1
        add[node] = 0


def update(node, l, r, ql, qr, b, c):
    if qr <= l or r <= ql:
        return
    if ql <= l and r <= qr:
        apply(node, r - l, b, c)
        return
    push(node, l, r)
    mid = (l + r) // 2
    update(2 * node, l, mid, ql, qr, b, c)
    update(2 * node + 1, mid, r, ql, qr, b, c)
    total[node] = (total[2 * node] + total[2 * node + 1]) % MOD


def query(node, l, r, ql, qr):
    if qr <= l or r <= ql:
        return 0
    if ql <= l and r <= qr:
        return total[node]
    push(node, l, r)
    mid = (l + r) // 2
    return (query(2 * node, l, mid, ql, qr) + query(2 * node + 1, mid, r, ql, qr)) % MOD


build(1, 0, n)
out = []
for _ in range(q):
    t = input().split()
    if t[0] == "0":
        update(1, 0, n, int(t[1]), int(t[2]), int(t[3]), int(t[4]))
    else:
        out.append(query(1, 0, n, int(t[1]), int(t[2])))
print("\n".join(map(str, out)))
