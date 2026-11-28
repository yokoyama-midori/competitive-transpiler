# competitive-verifier: PROBLEM https://judge.yosupo.jp/problem/enumerate_quotients
import sys
from math import isqrt

n = int(sys.stdin.readline())
s = isqrt(n)
res = set()
for x in range(1, s + 1):
    res.add(n // x)
    if n // (n // x) == x:
        res.add(x)
ans = sorted(res)
print(len(ans))
print(*ans)
