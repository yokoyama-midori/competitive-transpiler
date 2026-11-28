# competitive-verifier: PROBLEM https://judge.yosupo.jp/problem/persistent_queue
import sys

input = sys.stdin.readline

q = int(input())
# 要素を、根からの経路（木の頂点）として持つ。版 = (末尾の頂点, すでに取り出した個数)
LOG = max(1, q.bit_length() + 1)
up = [[0] for _ in range(LOG)]
depth = [0]
value = [0]
tail = [0]  # 版 -1（空）は、添字 0 に入れる（版 t は、添字 t + 1）
taken = [0]

out = []
for _ in range(q):
    t = input().split()
    version = int(t[1]) + 1
    if t[0] == "0":
        node = len(depth)
        p = tail[version]
        depth.append(depth[p] + 1)
        value.append(int(t[2]))
        up[0].append(p)
        for k in range(1, LOG):
            up[k].append(up[k - 1][up[k - 1][node]])
        tail.append(node)
        taken.append(taken[version])
    else:
        # 先頭の要素は、末尾の頂点から見て、深さが taken + 1 の祖先
        node = tail[version]
        steps = depth[node] - (taken[version] + 1)
        for k in range(LOG):
            if (steps >> k) & 1:
                node = up[k][node]
        out.append(value[node])
        tail.append(tail[version])
        taken.append(taken[version] + 1)
print("\n".join(map(str, out)))
