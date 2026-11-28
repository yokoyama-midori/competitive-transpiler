# competitive-verifier: PROBLEM https://judge.yosupo.jp/problem/longest_common_substring
import sys

s = sys.stdin.readline().strip()
t = sys.stdin.readline().strip()
ls = len(s)
u = s + "{" + t
n = len(u)

# 接尾辞配列（倍加法）と LCP 配列（Kasai 法）
sa = list(range(n))
rank = [ord(c) for c in u]
k = 1
while True:
    key = [rank[i] * (n + 1000) + (rank[i + k] + 1 if i + k < n else 0) for i in range(n)]
    sa.sort(key=lambda i: key[i])
    new_rank = [0] * n
    for idx in range(1, n):
        new_rank[sa[idx]] = new_rank[sa[idx - 1]] + (1 if key[sa[idx]] != key[sa[idx - 1]] else 0)
    rank = new_rank
    if rank[sa[-1]] == n - 1:
        break
    k *= 2

lcp = [0] * n  # lcp[r]: 接尾辞 sa[r - 1] と sa[r] の共通接頭辞の長さ
h = 0
for i in range(n):
    if rank[i] == 0:
        h = 0
        continue
    j = sa[rank[i] - 1]
    while i + h < n and j + h < n and u[i + h] == u[j + h]:
        h += 1
    lcp[rank[i]] = h
    if h > 0:
        h -= 1

best = 0
ba = bb = 0
for r in range(1, n):
    i = sa[r - 1]
    j = sa[r]
    if (i < ls) != (j < ls) and i != ls and j != ls:
        if lcp[r] > best:
            best = lcp[r]
            if i < ls:
                ba, bb = i, j - ls - 1
            else:
                ba, bb = j, i - ls - 1
if best == 0:
    print(0, 0, 0, 0)
else:
    print(ba, ba + best, bb, bb + best)
