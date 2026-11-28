# competitive-verifier: PROBLEM https://judge.yosupo.jp/problem/stern_brocot_tree
import sys

input = sys.stdin.readline


def encode(a, b):
    # 1/1 から a/b への、Stern-Brocot 木での経路を、連長圧縮した (文字, 個数) の列
    letters = []
    counts = []
    while a != b:
        if a > b:
            k = (a - 1) // b
            letters.append("R")
            counts.append(k)
            a -= k * b
        else:
            k = (b - 1) // a
            letters.append("L")
            counts.append(k)
            b -= k * a
    return letters, counts


def decode(letters, counts):
    # 経路をたどって、節点 (a, b) と、その区間の両端 lo = (lo_a, lo_b)、hi = (hi_a, hi_b) を返す
    cur_a, cur_b = 1, 1
    lo_a, lo_b = 0, 1
    hi_a, hi_b = 1, 0
    for i in range(len(letters)):
        n = counts[i]
        if n == 0:
            continue
        if letters[i] == "R":
            lo_a = cur_a + (n - 1) * hi_a
            lo_b = cur_b + (n - 1) * hi_b
            cur_a += n * hi_a
            cur_b += n * hi_b
        else:
            hi_a = cur_a + (n - 1) * lo_a
            hi_b = cur_b + (n - 1) * lo_b
            cur_a += n * lo_a
            cur_b += n * lo_b
    return cur_a, cur_b, lo_a, lo_b, hi_a, hi_b


t = int(input())
out = []
for _ in range(t):
    tok = input().split()
    kind = tok[0]
    if kind == "ENCODE_PATH":
        letters, counts = encode(int(tok[1]), int(tok[2]))
        parts = [str(len(letters))]
        for i in range(len(letters)):
            parts.append(letters[i])
            parts.append(str(counts[i]))
        out.append(" ".join(parts))
    elif kind == "DECODE_PATH":
        k = int(tok[1])
        letters = [tok[2 + 2 * i] for i in range(k)]
        counts = [int(tok[3 + 2 * i]) for i in range(k)]
        a, b, _, _, _, _ = decode(letters, counts)
        out.append(f"{a} {b}")
    elif kind == "LCA":
        l1, c1 = encode(int(tok[1]), int(tok[2]))
        l2, c2 = encode(int(tok[3]), int(tok[4]))
        letters = []
        counts = []
        i = 0
        while i < len(l1) and i < len(l2) and l1[i] == l2[i]:
            letters.append(l1[i])
            if c1[i] == c2[i]:
                counts.append(c1[i])
                i += 1
            else:
                counts.append(min(c1[i], c2[i]))
                break
        a, b, _, _, _, _ = decode(letters, counts)
        out.append(f"{a} {b}")
    elif kind == "ANCESTOR":
        k = int(tok[1])
        letters, counts = encode(int(tok[2]), int(tok[3]))
        if k > sum(counts):
            out.append("-1")
        else:
            use_letters = []
            use_counts = []
            left = k
            for i in range(len(letters)):
                if left == 0:
                    break
                take = min(left, counts[i])
                use_letters.append(letters[i])
                use_counts.append(take)
                left -= take
            a, b, _, _, _, _ = decode(use_letters, use_counts)
            out.append(f"{a} {b}")
    else:
        letters, counts = encode(int(tok[1]), int(tok[2]))
        _, _, lo_a, lo_b, hi_a, hi_b = decode(letters, counts)
        out.append(f"{lo_a} {lo_b} {hi_a} {hi_b}")
print("\n".join(out))
