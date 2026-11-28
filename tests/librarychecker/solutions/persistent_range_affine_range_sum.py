# competitive-verifier: PROBLEM https://judge.yosupo.jp/problem/persistent_range_affine_range_sum
import sys

input = sys.stdin.readline

MOD = 998244353

n, q = map(int, input().split())
a = list(map(int, input().split()))

# 永続セグメント木（パスのコピー）。節点 0 は存在しない。配列の各要素は、節点ごとの値
left = [0]
right = [0]
total = [0]
mul = [1]
add = [0]


def new_node(l, r, s, b, c):
    left.append(l)
    right.append(r)
    total.append(s)
    mul.append(b)
    add.append(c)
    return len(total) - 1


def build(lo, hi):
    if hi - lo == 1:
        return new_node(0, 0, a[lo] % MOD, 1, 0)
    mid = (lo + hi) // 2
    l = build(lo, mid)
    r = build(mid, hi)
    return new_node(l, r, (total[l] + total[r]) % MOD, 1, 0)


def apply_copy(x, length, b, c):
    # 節点 x に、a <- b * a + c を適用した、新しい節点
    return new_node(left[x], right[x], (b * total[x] + c * length) % MOD, mul[x] * b % MOD, (add[x] * b + c) % MOD)


def push_copy(x, lo, hi):
    # 遅延を、子へ渡した新しい節点（元の節点は変えない）
    if mul[x] == 1 and add[x] == 0:
        return new_node(left[x], right[x], total[x], 1, 0)
    mid = (lo + hi) // 2
    l = apply_copy(left[x], mid - lo, mul[x], add[x])
    r = apply_copy(right[x], hi - mid, mul[x], add[x])
    return new_node(l, r, total[x], 1, 0)


def update(x, lo, hi, l, r, b, c):
    if r <= lo or hi <= l:
        return x
    if l <= lo and hi <= r:
        return apply_copy(x, hi - lo, b, c)
    y = push_copy(x, lo, hi)
    mid = (lo + hi) // 2
    left[y] = update(left[y], lo, mid, l, r, b, c)
    right[y] = update(right[y], mid, hi, l, r, b, c)
    total[y] = (total[left[y]] + total[right[y]]) % MOD
    return y


def copy_range(x, s, lo, hi, l, r):
    # 版 x の [l, r) を、版 s の同じ範囲で置き換える
    if r <= lo or hi <= l:
        return x
    sp = push_copy(s, lo, hi) if not (l <= lo and hi <= r) else s
    if l <= lo and hi <= r:
        return s
    y = push_copy(x, lo, hi)
    mid = (lo + hi) // 2
    left[y] = copy_range(left[y], left[sp], lo, mid, l, r)
    right[y] = copy_range(right[y], right[sp], mid, hi, l, r)
    total[y] = (total[left[y]] + total[right[y]]) % MOD
    return y


def query(x, lo, hi, l, r):
    if r <= lo or hi <= l:
        return 0
    if l <= lo and hi <= r:
        return total[x]
    mid = (lo + hi) // 2
    part = query(left[x], lo, mid, l, r) + query(right[x], mid, hi, l, r)
    overlap = min(hi, r) - max(lo, l)
    return (mul[x] * part + add[x] * overlap) % MOD


roots = [build(0, n)]  # roots[0] が版 -1。版 i は roots[i + 1]
out = []
for i in range(q):
    t = input().split()
    k = int(t[1]) + 1
    if t[0] == "0":
        l = int(t[2])
        r = int(t[3])
        roots.append(update(roots[k], 0, n, l, r, int(t[4]), int(t[5])))
    elif t[0] == "1":
        s = int(t[2]) + 1
        roots.append(copy_range(roots[k], roots[s], 0, n, int(t[3]), int(t[4])))
    else:
        roots.append(roots[k])
        out.append(query(roots[k], 0, n, int(t[2]), int(t[3])))
print("\n".join(map(str, out)))
