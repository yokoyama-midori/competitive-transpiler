# competitive-verifier: PROBLEM https://judge.yosupo.jp/problem/staticrmq
import sys

input = sys.stdin.readline

n, q = map(int, input().split())
a = list(map(int, input().split()))

# スパーステーブル
table = [a]
j = 1
while 2 * j <= n:
    prev = table[-1]
    table.append([min(prev[i], prev[i + j]) for i in range(len(prev) - j)])
    j *= 2

out = []
for _ in range(q):
    l, r = map(int, input().split())
    k = (r - l).bit_length() - 1
    row = table[k]
    out.append(min(row[l], row[r - (1 << k)]))
print("\n".join(map(str, out)))
