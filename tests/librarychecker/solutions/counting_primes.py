# competitive-verifier: PROBLEM https://judge.yosupo.jp/problem/counting_primes
import sys
from math import isqrt

n = int(sys.stdin.readline())
r = isqrt(n)

# Lucy_Hedgehog 法。small[i]: i 以下の素数の個数、large[i]: n // i 以下の素数の個数（篩の途中の値）
small = [i - 1 for i in range(r + 1)]
small[0] = 0
large = [0] * (r + 1)
for i in range(1, r + 1):
    large[i] = n // i - 1

for p in range(2, r + 1):
    if small[p] == small[p - 1]:
        continue
    pc = small[p - 1]
    p2 = p * p
    for i in range(1, min(r, n // p2) + 1):
        d = i * p
        if d <= r:
            large[i] -= large[d] - pc
        else:
            large[i] -= small[n // d] - pc
    for i in range(r, p2 - 1, -1):
        small[i] -= small[i // p] - pc
print(large[1])
