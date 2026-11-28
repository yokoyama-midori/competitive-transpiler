import sys

input = sys.stdin.readline

n = int(input())
a = list(map(int, input().split()))
line = input()
print(n, sum(a), repr(line))
s = sys.stdin.readline().rstrip()
print(s)
rest = sys.stdin.read()
print(repr(rest))
print(repr(sys.stdin.readline()))
