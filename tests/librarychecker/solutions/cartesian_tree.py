# competitive-verifier: PROBLEM https://judge.yosupo.jp/problem/cartesian_tree
import sys

input = sys.stdin.readline

n = int(input())
a = list(map(int, input().split()))
parent = list(range(n))
stack = []
for i in range(n):
    last = -1
    while stack and a[stack[-1]] > a[i]:
        last = stack.pop()
    if last != -1:
        parent[last] = i
    if stack:
        parent[i] = stack[-1]
    stack.append(i)
print(*parent)
