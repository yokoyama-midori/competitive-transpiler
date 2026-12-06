# 変換のオプション: --int-overflow=promote
# Single-assignment len() values and for-range counters stay in int64; values that
# can leave int64 still use big integers.

def indexed(values):
    n = len(values)
    total = 0
    for i in range(n):
        total += values[i] * i
    last = n - 1
    total += values[last]
    return total

def direct(values):
    total = 0
    for i in range(len(values)):
        total += values[i]
    return total

def reverse(values):
    n = len(values)
    out = []
    for i in range(n - 1, -1, -1):
        out.append(values[i])
    return out

def strings(s):
    n = len(s)
    out = ""
    for i in range(n):
        out += s[n - 1 - i]
    return out

def mixed(values, huge):
    n = len(values)
    print(n + huge)
    print(n * n)
    print(n * huge)
    print(n < huge)
    return n

def store(values):
    n = len(values)
    for i in range(n):
        values[i] = values[i] + n
    return values

def lengths(d, st):
    n = len(d)
    m = len(st)
    return n + m

print(indexed([3, 1, 4, 1, 5, 9, 2, 6]))
print(direct([10, 20, 30]))
print(reverse([1, 2, 3, 4, 5]))
print(strings("abcde"))
print(mixed([1, 2, 3], 1 << 70))
print(store([1, 2, 3]))
print(lengths({"a": 1, "b": 2}, {1, 2, 3}))
print(indexed([0] * 300))
