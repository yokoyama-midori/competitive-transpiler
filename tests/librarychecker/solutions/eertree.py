# competitive-verifier: PROBLEM https://judge.yosupo.jp/problem/eertree
import sys

s = sys.stdin.readline().strip()
n = len(s)

# 節点 0 が奇数長の根（長さ -1）、節点 1 が偶数長の根（長さ 0）
length = [-1, 0]
link = [0, 0]
parent = [0, 0]
nxt = [-1] * (26 * (n + 2))
last = 1
suffix_nodes = []
for i in range(n):
    ch = s[i]
    c = ord(ch) - 97
    cur = last
    while True:
        j = i - length[cur] - 1
        if j >= 0 and s[j] == ch:
            break
        cur = link[cur]
    if nxt[cur * 26 + c] != -1:
        last = nxt[cur * 26 + c]
    else:
        node = len(length)
        length.append(length[cur] + 2)
        parent.append(cur)
        if length[node] == 1:
            link.append(1)
        else:
            p = link[cur]
            while True:
                j = i - length[p] - 1
                if j >= 0 and s[j] == ch:
                    break
                p = link[p]
            link.append(nxt[p * 26 + c])
        nxt[cur * 26 + c] = node
        last = node
    suffix_nodes.append(last)


def number(node):
    # 奇数長の根は -1、偶数長の根は 0、それ以外は作られた順に 1, 2, ...
    return node - 1


count = len(length) - 2
out = [str(count)]
for v in range(2, len(length)):
    out.append(f"{number(parent[v])} {number(link[v])}")
out.append(" ".join(str(number(v)) for v in suffix_nodes))
print("\n".join(out))
