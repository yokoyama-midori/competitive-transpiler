# competitive-verifier: PROBLEM https://judge.yosupo.jp/problem/static_range_sum_with_upper_bound
import sys

input = sys.stdin.readline

n, q = map(int, input().split())
a = list(map(int, input().split()))
queries = []
for i in range(q):
    l, r, x = map(int, input().split())
    queries.append((x, l, r, i))
queries.sort()
order = sorted(range(n), key=lambda i: a[i])

# 値の小さい要素から Fenwick 木に入れ、x 以下の要素の個数と和を、区間で求める
cnt = [0] * (n + 1)
total = [0] * (n + 1)


def add(i, v):
    i += 1
    while i <= n:
        cnt[i] += 1
        total[i] += v
        i += i & -i


def prefix(i):
    c = 0
    s = 0
    while i > 0:
        c += cnt[i]
        s += total[i]
        i -= i & -i
    return c, s


ans_c = [0] * q
ans_s = [0] * q
j = 0
for x, l, r, i in queries:
    while j < n and a[order[j]] <= x:
        add(order[j], a[order[j]])
        j += 1
    cr, sr = prefix(r)
    cl, sl = prefix(l)
    ans_c[i] = cr - cl
    ans_s[i] = sr - sl
print("\n".join(f"{ans_c[i]} {ans_s[i]}" for i in range(q)))
