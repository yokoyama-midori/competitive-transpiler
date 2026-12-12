# Tuple assignment including an alias (INF, ipt = float('inf'), sys.stdin.readline)
import sys
INF, LINF, ipt = float('inf'), 1 << 60, sys.stdin.readline
n = int(ipt())
a = list(map(int, ipt().split()))
print(INF, LINF, n, a)
def f():
    x, rl = 5, sys.stdin.readline
    return x + int(rl())
print(f())
