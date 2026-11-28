# 要素数が少ない、非常に大きな範囲の range（CPython の test_range 由来）。要素を並べずに、長さを計算する
import sys
print(len(range(0, sys.maxsize, sys.maxsize - 1)))
print(len(range(0, 2 ** 62, 2 ** 62 - 1)), len(range(10, 0, -3)), len(range(5, 5)), len(range(0, 10 ** 18, 10 ** 17)))
for i in range(0, sys.maxsize, sys.maxsize // 3):
    print(i)
