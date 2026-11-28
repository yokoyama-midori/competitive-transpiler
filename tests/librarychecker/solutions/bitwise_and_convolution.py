# competitive-verifier: PROBLEM https://judge.yosupo.jp/problem/bitwise_and_convolution
import sys

input = sys.stdin.readline

MOD = 998244353

n = int(input())
size = 1 << n
a = list(map(int, input().split()))
b = list(map(int, input().split()))


def superset_sum(f):
    h = 1
    while h < size:
        for i in range(size):
            if not i & h:
                f[i] = (f[i] + f[i | h]) % MOD
        h *= 2


def superset_difference(f):
    h = 1
    while h < size:
        for i in range(size):
            if not i & h:
                f[i] = (f[i] - f[i | h]) % MOD
        h *= 2


superset_sum(a)
superset_sum(b)
c = [a[i] * b[i] % MOD for i in range(size)]
superset_difference(c)
print(*c)
