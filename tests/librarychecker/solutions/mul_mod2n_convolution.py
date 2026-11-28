# competitive-verifier: PROBLEM https://judge.yosupo.jp/problem/mul_mod2n_convolution
import sys

MOD = 998244353
G = 3


def ntt(a, invert):
    n = len(a)
    j = 0
    for i in range(1, n):
        bit = n >> 1
        while j & bit:
            j ^= bit
            bit >>= 1
        j ^= bit
        if i < j:
            a[i], a[j] = a[j], a[i]
    length = 2
    while length <= n:
        w = pow(G, (MOD - 1) // length, MOD)
        if invert:
            w = pow(w, MOD - 2, MOD)
        half = length >> 1
        ws = [1] * half
        for k in range(1, half):
            ws[k] = ws[k - 1] * w % MOD
        for i in range(0, n, length):
            for k in range(half):
                u = a[i + k]
                v = a[i + k + half] * ws[k] % MOD
                a[i + k] = (u + v) % MOD
                a[i + k + half] = (u - v) % MOD
        length <<= 1
    if invert:
        inv_n = pow(n, MOD - 2, MOD)
        for i in range(n):
            a[i] = a[i] * inv_n % MOD


data = sys.stdin.buffer.read().split()
n = int(data[0])
size = 1 << n
a = [int(data[1 + i]) for i in range(size)]
b = [int(data[1 + size + i]) for i in range(size)]
sum_a = sum(a) % MOD
sum_b = sum(b) % MOD
c = [0] * size

if n <= 2:
    for i in range(size):
        for j in range(size):
            k = i * j % size
            c[k] = (c[k] + a[i] * b[j]) % MOD
    print(*c)
    sys.exit()

mask = size - 1
# 奇数 u（2^n 未満）の、(-1)^s * 5^t への分解
sgn = [0] * size
lg = [0] * size
pw5 = [1] * (size // 4)
v = 1
for t in range(size // 4):
    pw5[t] = v
    sgn[v] = 0
    lg[v] = t
    nv = (size - v) & mask
    sgn[nv] = 1
    lg[nv] = t
    v = v * 5 & mask

# 2 の冪 e ごとに、要素（奇数部分 u を持つもの）の、値・符号・指数
class_val_a = []
class_val_b = []
class_sg = []
class_lg = []
for e in range(n):
    va = []
    vb = []
    sg = []
    lgs = []
    for u in range(1, size >> e, 2):
        i = u << e
        va.append(a[i])
        vb.append(b[i])
        sg.append(sgn[u])
        lgs.append(lg[u])
    class_val_a.append(va)
    class_val_b.append(vb)
    class_sg.append(sg)
    class_lg.append(lgs)

for s_total in range(n):
    level = n - s_total  # 単数群は、2^level を法とする
    t_len = 1
    if level > 2:
        t_len = 1 << (level - 2)
    sz = 2
    while sz < 2 * t_len:
        sz <<= 1
    acc0 = [0] * sz
    acc1 = [0] * sz
    for e1 in range(s_total + 1):
        e2 = s_total - e1
        arrays = []
        for which in range(2):
            vals = class_val_a[e1] if which == 0 else class_val_b[e2]
            sg = class_sg[e1] if which == 0 else class_sg[e2]
            lgs = class_lg[e1] if which == 0 else class_lg[e2]
            x0 = [0] * sz
            x1 = [0] * sz
            for idx in range(len(vals)):
                tt = lgs[idx] & (t_len - 1)
                if level >= 2 and sg[idx] == 1:
                    x1[tt] = (x1[tt] + vals[idx]) % MOD
                else:
                    x0[tt] = (x0[tt] + vals[idx]) % MOD
            ntt(x0, False)
            ntt(x1, False)
            arrays.append(x0)
            arrays.append(x1)
        a0 = arrays[0]
        a1 = arrays[1]
        b0 = arrays[2]
        b1 = arrays[3]
        for i in range(sz):
            acc0[i] = (acc0[i] + a0[i] * b0[i] + a1[i] * b1[i]) % MOD
            acc1[i] = (acc1[i] + a0[i] * b1[i] + a1[i] * b0[i]) % MOD
    ntt(acc0, True)
    ntt(acc1, True)
    lmask = (1 << level) - 1
    for tt in range(sz):
        t_eff = tt & (t_len - 1)
        w = pw5[t_eff] & lmask
        k = w << s_total
        c[k] = (c[k] + acc0[tt]) % MOD
        if level >= 2:
            w2 = (-w) & lmask
            k2 = w2 << s_total
            c[k2] = (c[k2] + acc1[tt]) % MOD

total = 0
for k in range(1, size):
    total += c[k]
c[0] = (sum_a * sum_b - total) % MOD
print(*c)
