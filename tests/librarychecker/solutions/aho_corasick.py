# competitive-verifier: PROBLEM https://judge.yosupo.jp/problem/aho_corasick
import sys

input = sys.stdin.readline

n = int(input())
strings = [input().strip() for _ in range(n)]
total = sum(len(t) for t in strings)

size = total + 1
nxt = [-1] * (26 * size)
parent = [0] * size
count = 1
ends = []
for t in strings:
    v = 0
    for ch in t:
        c = ord(ch) - 97
        if nxt[v * 26 + c] == -1:
            nxt[v * 26 + c] = count
            parent[count] = v
            count += 1
        v = nxt[v * 26 + c]
    ends.append(v)

# 幅優先で、suffix link を求める。存在しない遷移は、suffix link をたどった先の遷移で埋める
link = [0] * count
queue = [0]
head = 0
while head < len(queue):
    v = queue[head]
    head += 1
    for c in range(26):
        u = nxt[v * 26 + c]
        if u != -1:
            link[u] = 0 if v == 0 else nxt[link[v] * 26 + c]
            queue.append(u)
        else:
            nxt[v * 26 + c] = 0 if v == 0 else nxt[link[v] * 26 + c]

out = [str(count)]
for v in range(1, count):
    out.append(f"{parent[v]} {link[v]}")
out.append(" ".join(map(str, ends)))
print("\n".join(out))
