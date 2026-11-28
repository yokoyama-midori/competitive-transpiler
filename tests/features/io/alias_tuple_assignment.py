# 別名を含むタプルどうしの代入（INF, ipt = float('inf'), sys.stdin.readline）。yukicoder no2924、no2927、no2928 由来
import sys
INF, LINF, ipt = float('inf'), 1 << 60, sys.stdin.readline
n = int(ipt())
a = list(map(int, ipt().split()))
print(INF, LINF, n, a)
def f():
    x, rl = 5, sys.stdin.readline
    return x + int(rl())
print(f())
