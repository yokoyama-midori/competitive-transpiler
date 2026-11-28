import sys

input = sys.stdin.buffer.readline
n = int(input())
a = list(map(int, input().split()))
s = input().rstrip().decode()
rest = sys.stdin.buffer.read().split()
print(n, a, s, len(s), [int(x) for x in rest])
print(sum(a) + n)
