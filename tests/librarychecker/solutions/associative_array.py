# competitive-verifier: PROBLEM https://judge.yosupo.jp/problem/associative_array
import sys

input = sys.stdin.readline

q = int(input())
a = {}
out = []
for _ in range(q):
    query = input().split()
    if query[0] == "0":
        a[int(query[1])] = int(query[2])
    else:
        out.append(a.get(int(query[1]), 0))
print("\n".join(map(str, out)))
