# competitive-verifier: PROBLEM https://judge.yosupo.jp/problem/convolution_mod_large
import sys

MOD = 998244353
G = 3
# 998244353 - 1 = 2**23 * 7 * 17, so transforms are limited to length 2**23.
MAX_LOG = 23
INV_G = pow(G, MOD - 2, MOD)


def build_roots(size, root):
    half = size >> 1
    roots = [0] * half
    if half == 0:
        return roots
    step = pow(root, (MOD - 1) // size, MOD)
    roots[0] = 1
    for k in range(1, half):
        roots[k] = roots[k - 1] * step % MOD
    return roots


def forward(a, roots):
    n = len(a)
    length = n
    while length >= 2:
        half = length >> 1
        stride = (n >> 1) // half
        for start in range(0, n, length):
            for k in range(half):
                i = start + k
                j = i + half
                x = a[i]
                y = a[j]
                s = x + y
                d = x - y
                a[i] = s - MOD if s >= MOD else s
                a[j] = (d + MOD if d < 0 else d) * roots[k * stride] % MOD
        length >>= 1


def inverse(a, roots, need):
    n = len(a)
    length = 2
    while length <= n:
        half = length >> 1
        stride = (n >> 1) // half
        for start in range(0, n, length):
            for k in range(half):
                i = start + k
                j = i + half
                x = a[i]
                y = a[j] * roots[k * stride] % MOD
                s = x + y
                d = x - y
                a[i] = s - MOD if s >= MOD else s
                a[j] = d + MOD if d < 0 else d
        length <<= 1
    inv_n = pow(n, MOD - 2, MOD)
    for i in range(need):
        a[i] = a[i] * inv_n % MOD


def read_blocks(readline, count, size, block):
    # Reads `count` integers into blocks padded to `size`. Reading directly
    # into padded blocks keeps peak memory below the 1 GiB limit.
    blocks = []
    remaining = count
    line = b""
    pos = 0
    total = 0
    while remaining > 0:
        take = block if remaining > block else remaining
        part = [0] * size
        got = 0
        while got < take:
            while pos < total and line[pos] <= 32:
                pos += 1
            if pos >= total:
                line = readline()
                if not line:
                    break
                pos = 0
                total = len(line)
                continue
            value = 0
            while pos < total and line[pos] > 32:
                value = value * 10 + line[pos] - 48
                pos += 1
            part[got] = value
            got += 1
        blocks.append(part)
        remaining -= take
    return blocks


def flush_chunk(chunk, started):
    if not chunk:
        return started
    if started:
        sys.stdout.write(" ")
    sys.stdout.write(" ".join(chunk))
    chunk.clear()
    return True


def convolve_blocks(left, right, size, block, need):
    roots = build_roots(size, G)
    for part in left:
        forward(part, roots)
    for part in right:
        forward(part, roots)
    roots = [0]

    inv_roots = build_roots(size, INV_G)
    na = len(left)
    nb = len(right)
    last = na + nb - 2
    carry = [0] * block
    chunk = []
    started = False

    for k in range(last + 1):
        acc = [0] * size
        lo = k - nb + 1
        if lo < 0:
            lo = 0
        hi = k
        if hi > na - 1:
            hi = na - 1
        for i in range(lo, hi + 1):
            p = left[i]
            q = right[k - i]
            for t in range(size):
                acc[t] = (acc[t] + p[t] * q[t]) % MOD
        inverse(acc, inv_roots, size)

        if k < last:
            for t in range(block):
                value = carry[t] + acc[t]
                chunk.append(str(value - MOD if value >= MOD else value))
                if len(chunk) >= 8192:
                    started = flush_chunk(chunk, started)
            for t in range(block):
                carry[t] = acc[block + t]
        else:
            rem = need - k * block
            first = block if rem > block else rem
            for t in range(first):
                value = carry[t] + acc[t]
                chunk.append(str(value - MOD if value >= MOD else value))
                if len(chunk) >= 8192:
                    started = flush_chunk(chunk, started)
            for t in range(block, rem):
                chunk.append(str(acc[t]))
                if len(chunk) >= 8192:
                    started = flush_chunk(chunk, started)

    flush_chunk(chunk, started)
    sys.stdout.write("\n")


def main():
    readline = sys.stdin.buffer.readline
    n, m = map(int, readline().split())
    if n == 0 or m == 0:
        return
    need = n + m - 1
    size = 1
    while size < need:
        size <<= 1
    if size > (1 << MAX_LOG):
        size = 1 << MAX_LOG
    block = size >> 1
    if block == 0:
        block = 1

    left = read_blocks(readline, n, size, block)
    right = read_blocks(readline, m, size, block)
    convolve_blocks(left, right, size, block, need)


main()
