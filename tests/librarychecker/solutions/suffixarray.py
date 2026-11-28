# competitive-verifier: PROBLEM https://judge.yosupo.jp/problem/suffixarray
import sys

s = sys.stdin.readline().strip()
n = len(s)

# 接尾辞配列（倍加法）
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
print(*sa)
