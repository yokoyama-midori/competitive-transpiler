# competitive-verifier: PROBLEM https://judge.yosupo.jp/problem/runenumerate
import sys

s = sys.stdin.readline().strip()
n = len(s)


def suffix_array(text):
    # 接尾辞配列（倍加法）と、各接尾辞の順位
    m = len(text)
    sa = list(range(m))
    rank = [ord(c) for c in text]
    k = 1
    while True:
        key = [rank[i] * (m + 1000) + (rank[i + k] + 1 if i + k < m else 0) for i in range(m)]
        sa.sort(key=lambda i: key[i])
        new_rank = [0] * m
        for idx in range(1, m):
            new_rank[sa[idx]] = new_rank[sa[idx - 1]] + (1 if key[sa[idx]] != key[sa[idx - 1]] else 0)
        rank = new_rank
        if rank[sa[-1]] == m - 1:
            break
        k *= 2
    return sa, rank


def build_lcp_table(text):
    # 接尾辞同士の最長共通接頭辞を、O(1) で答えるための、スパーステーブル（Kasai 法で求めた LCP 配列から作る）
    m = len(text)
    sa, rank = suffix_array(text)
    lcp = [0] * m
    h = 0
    for i in range(m):
        if rank[i] == 0:
            h = 0
            continue
        j = sa[rank[i] - 1]
        while i + h < m and j + h < m and text[i + h] == text[j + h]:
            h += 1
        lcp[rank[i]] = h
        if h > 0:
            h -= 1
    table = [lcp]
    k = 1
    while 2 * k <= m:
        prev = table[-1]
        table.append([min(prev[i], prev[i + k]) for i in range(len(prev) - k)])
        k *= 2
    return rank, table


def lcp_of(rank, table, m, i, j):
    if i >= m or j >= m:
        return 0
    if i == j:
        return m - i
    a = rank[i]
    b = rank[j]
    if a > b:
        a, b = b, a
    lo = a + 1
    length = b - a
    k = length.bit_length() - 1
    row = table[k]
    return min(row[lo], row[b - (1 << k) + 1])


rank_f, table_f = build_lcp_table(s)
rank_r, table_r = build_lcp_table(s[::-1])

runs = {}
for p in range(1, n // 2 + 1):
    for i in range(0, n - p, p):
        j = i + p
        forward = lcp_of(rank_f, table_f, n, i, j)
        # i - 1 と j - 1 から、左へ何文字一致するか（反転した文字列での、位置 n - i と n - j の LCP）
        backward = lcp_of(rank_r, table_r, n, n - i, n - j) if i > 0 else 0
        if forward + backward >= p:
            l = i - backward
            r = j + forward
            if (l, r) not in runs:
                runs[(l, r)] = p
result = sorted((p, l, r) for (l, r), p in runs.items())
out = [str(len(result))]
for p, l, r in result:
    out.append(f"{p} {l} {r}")
print("\n".join(out))
