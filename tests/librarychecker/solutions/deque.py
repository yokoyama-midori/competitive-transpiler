# competitive-verifier: PROBLEM https://judge.yosupo.jp/problem/deque
import sys
from collections import deque

input = sys.stdin.readline

q = int(input())
d = deque()
out = []
for _ in range(q):
    query = input().split()
    t = query[0]
    if t == "0":
        d.appendleft(int(query[1]))
    elif t == "1":
        d.append(int(query[1]))
    elif t == "2":
        d.popleft()
    elif t == "3":
        d.pop()
    else:
        out.append(d[int(query[1])])
print("\n".join(map(str, out)))
