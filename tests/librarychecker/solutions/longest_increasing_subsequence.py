# competitive-verifier: PROBLEM https://judge.yosupo.jp/problem/longest_increasing_subsequence
import sys
from bisect import bisect_left

input = sys.stdin.readline

n = int(input())
a = list(map(int, input().split()))

tails = []
tails_idx = []
prev = [-1] * n
for i, x in enumerate(a):
    k = bisect_left(tails, x)
    if k == len(tails):
        tails.append(x)
        tails_idx.append(i)
    else:
        tails[k] = x
        tails_idx[k] = i
    if k > 0:
        prev[i] = tails_idx[k - 1]

res = []
i = tails_idx[-1]
while i != -1:
    res.append(i)
    i = prev[i]
res.reverse()
print(len(res))
print(*res)
