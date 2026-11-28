# competitive-verifier: PROBLEM https://judge.yosupo.jp/problem/intersection_of_f2_vector_spaces
import sys

data = sys.stdin.buffer.read().split()
t = int(data[0])
pos = 1
out = []
for _ in range(t):
    n = int(data[pos])
    pos += 1
    vectors = []
    for i in range(n):
        u = int(data[pos + i])
        vectors.append((u << 30) | u)
    pos += n
    m = int(data[pos])
    pos += 1
    for i in range(m):
        vectors.append(int(data[pos + i]) << 30)
    pos += m
    # xor 基底を、最上位ビットごとに作る。上位 30 ビットが 0 になった基底が、共通部分の基底（下位 30 ビット）
    basis = [0] * 60
    for x in vectors:
        while x != 0:
            hb = x.bit_length() - 1
            if basis[hb] == 0:
                basis[hb] = x
                break
            x ^= basis[hb]
    res = []
    for hb in range(30):
        if basis[hb] != 0:
            res.append(basis[hb])
    out.append(str(len(res)) + "".join(" " + str(w) for w in res))
print("\n".join(out))
