# competitive-verifier: PROBLEM https://judge.yosupo.jp/problem/range_affine_range_sum_large_array
import sys

input = sys.stdin.readline


MOD = 998244353

n, q = map(int, input().split())

# 動的セグメント木。節点 0 は存在しない節点。区間 [0, n) の根は、節点 1
left = [0, 0]
right = [0, 0]
total = [0, 0]
lazy_b = [1, 1]
lazy_c = [0, 0]


def new_node():
    left.append(0)
    right.append(0)
    total.append(0)
    lazy_b.append(1)
    lazy_c.append(0)
    return len(total) - 1


def apply(node, length, b, c):
    total[node] = (b * total[node] + c * length) % MOD
    lazy_b[node] = lazy_b[node] * b % MOD
    lazy_c[node] = (lazy_c[node] * b + c) % MOD


def push(node, lo, hi):
    if lazy_b[node] != 1 or lazy_c[node] != 0:
        if left[node] == 0:
            left[node] = new_node()
        if right[node] == 0:
            right[node] = new_node()
        mid = (lo + hi) // 2
        apply(left[node], mid - lo, lazy_b[node], lazy_c[node])
        apply(right[node], hi - mid, lazy_b[node], lazy_c[node])
        lazy_b[node] = 1
        lazy_c[node] = 0


def update(node, lo, hi, ql, qr, b, c):
    if qr <= lo or hi <= ql:
        return
    if ql <= lo and hi <= qr:
        apply(node, hi - lo, b, c)
        return
    push(node, lo, hi)
    mid = (lo + hi) // 2
    if left[node] == 0:
        left[node] = new_node()
    if right[node] == 0:
        right[node] = new_node()
    update(left[node], lo, mid, ql, qr, b, c)
    update(right[node], mid, hi, ql, qr, b, c)
    total[node] = (total[left[node]] + total[right[node]]) % MOD


def query(node, lo, hi, ql, qr):
    if node == 0 or qr <= lo or hi <= ql:
        return 0
    if ql <= lo and hi <= qr:
        return total[node]
    push(node, lo, hi)
    mid = (lo + hi) // 2
    return (query(left[node], lo, mid, ql, qr) + query(right[node], mid, hi, ql, qr)) % MOD


out = []
for _ in range(q):
    t = input().split()
    if t[0] == "0":
        update(1, 0, n, int(t[1]), int(t[2]), int(t[3]), int(t[4]))
    else:
        out.append(query(1, 0, n, int(t[1]), int(t[2])))
print("\n".join(map(str, out)))
