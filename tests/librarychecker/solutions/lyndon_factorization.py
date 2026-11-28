# competitive-verifier: PROBLEM https://judge.yosupo.jp/problem/lyndon_factorization
import sys

s = sys.stdin.readline().strip()
n = len(s)

# Duval のアルゴリズム
res = [0]
i = 0
while i < n:
    j = i + 1
    k = i
    while j < n and s[k] <= s[j]:
        if s[k] < s[j]:
            k = i
        else:
            k += 1
        j += 1
    while i <= k:
        i += j - k
        res.append(i)
print(*res)
