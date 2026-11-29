# competitive-verifier: PROBLEM https://judge.yosupo.jp/problem/enumerate_primes
from math import isqrt

BLOCK_SIZE = 1 << 18


def base_primes(limit):
    # Index i represents the odd number 2*i + 3.
    size = (limit - 1) // 2
    flags = [True] * max(0, size)
    primes = []
    for i, prime_flag in enumerate(flags):
        if prime_flag:
            p = 2 * i + 3
            primes.append(p)
            start = (p * p - 3) // 2
            if start < size:
                flags[start::p] = [False] * ((size - 1 - start) // p + 1)
    return primes


n, a, b = map(int, input().split())
small_primes = base_primes(isqrt(n))
selected = []
count = 0
next_rank = b
if n >= 2:
    if next_rank == 0:
        selected.append(2)
        next_rank += a
    count = 1

for low in range(3, n + 1, 2 * BLOCK_SIZE):
    size = min(BLOCK_SIZE, (n - low) // 2 + 1)
    high = low + 2 * (size - 1)
    flags = [True] * size
    for p in small_primes:
        square = p * p
        if square > high:
            break
        multiple = max(square, ((low + p - 1) // p) * p)
        if multiple % 2 == 0:
            multiple += p
        start = (multiple - low) // 2
        if start < size:
            flags[start::p] = [False] * ((size - 1 - start) // p + 1)

    for i, prime_flag in enumerate(flags):
        if prime_flag:
            if count == next_rank:
                selected.append(low + 2 * i)
                next_rank += a
            count += 1

print(count, len(selected))
print(*selected)
