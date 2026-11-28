# 変換時の警告: int と float が混在
NEG = float("-inf")
a = [0] + [NEG] * 3
print(len(a), a[0] < 1, a[1])
b = [1] + [2.5]
print(len(b), b[1])
