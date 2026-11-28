import sys
from sys import setrecursionlimit

sys.setrecursionlimit(10**6)
sys.set_int_max_str_digits(0)
setrecursionlimit(200000)


def depth(n):
    if n == 0:
        return 0
    return depth(n - 1) + 1


sys.stdout.write("abc\n")
k = sys.stdout.write("xy")
sys.stdout.write("\n")
print(k, sys.maxsize)
print(depth(100000))
sys.stdout.flush()
if k == 2:
    sys.exit(3)
print("unreachable")
