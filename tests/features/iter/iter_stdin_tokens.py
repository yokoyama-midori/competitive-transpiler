import sys

tokens = iter(sys.stdin.read().split())
t = int(next(tokens))
for _ in range(t):
    n = int(next(tokens))
    xs = [int(next(tokens)) for _ in range(n)]
    print(n, sum(xs), max(xs))
