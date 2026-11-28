def k(a, *, scale=2, off=0):
    return a * scale + off


def lcm_mod(*x, mod):
    r = 1
    for v in x:
        r = r * v % mod
    return r


print(k(3), k(3, scale=5), k(3, off=1, scale=4))
print(lcm_mod(2, 3, 4, mod=7), lcm_mod(mod=5))
