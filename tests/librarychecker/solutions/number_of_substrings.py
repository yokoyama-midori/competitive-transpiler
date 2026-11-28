# competitive-verifier: PROBLEM https://judge.yosupo.jp/problem/number_of_substrings
import sys

s = sys.stdin.readline().strip()
n = len(s)

sa = list(range(n))
rank = [ord(c) for c in s]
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

# Kasai 法で LCP 配列を求める
lcp_sum = 0
h = 0
for i in range(n):
    if rank[i] == 0:
        h = 0
        continue
    j = sa[rank[i] - 1]
    while i + h < n and j + h < n and s[i + h] == s[j + h]:
        h += 1
    lcp_sum += h
    if h > 0:
        h -= 1
print(n * (n + 1) // 2 - lcp_sum)
