import math

big = (1 << 62) - 1 + (1 << 62)  # 2**63 - 1
low = -(1 << 62) - (1 << 62)  # -2**63
print(big, low)
print(big - 1 + 1, low + 1 - 1, big * 1, low * 1, big // 1, low // 1)
print(low % -1, low % 7, divmod(low, 3), divmod(big, -4))
print(abs(low + 1), -(low + 1), -big)
print(3 ** 39, 7 ** 22, 2 ** 62, (-2) ** 62)
print(1 << 62, big >> 62, big >> 100, low >> 100, low >> 62)
print(int("9223372036854775807"), int("-9223372036854775808"), int("  +42  "), int("0000000000000000000000000000012"))
print(int(9.2e18), int(-9.2e18), math.floor(-9.2e18), math.ceil(9.2e18))
print(sum([big, low]), sum([big, low, 5]), sum([1 << 61, 1 << 61, 1 << 61]))
print(math.factorial(20), math.comb(66, 33), math.perm(20), math.perm(20, 5))
print(pow(2, 100, 10**9 + 7), pow(low, 2, 1000))
