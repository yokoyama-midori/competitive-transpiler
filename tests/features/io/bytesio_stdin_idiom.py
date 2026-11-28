import io
import os

input = io.BytesIO(os.read(0, 1 << 16)).readline
n = int(input())
a = list(map(int, input().split()))
words = input().split()
print(n, sum(a), words)
rest = input()
print(rest, input(), input())
