MOD = 998244353
NEG = -7

for a in (0, 1, -1, 5, -5, 123456789, -123456789, 2**62, -(2**62)):
    print(a % MOD, a // MOD, a % NEG, a // NEG, a % -1, a // -1)

for a in (-17, -7, -1, 0, 1, 7, 17):
    for b in (-13, -3, -1, 1, 3, 13):
        print(a, b, a % b, a // b)
