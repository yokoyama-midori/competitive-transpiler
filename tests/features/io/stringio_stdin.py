import io
import sys

DEBUG = True
if DEBUG:
    sys.stdin = io.StringIO("3\n1 2 3\nhello world\n")

n = int(input())
a = list(map(int, input().split()))
print(n, sum(a))
print(sys.stdin.readline().strip())
sys.stdin = io.StringIO("7 8\n")
x, y = map(int, input().split())
print(x * y)
