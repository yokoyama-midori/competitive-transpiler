# ユニオン型の値への添字の代入、大小比較、整数が必要な場所（添字、range）、for の変数
import sys

n = len(sys.argv)
b = [1, 2, 3] if n < 3 else (4, 5)
b[0] = 9
b[1] += 5
print(b)
d = (1, 2) if n < 3 else [1]
try:
    d[0] = 5
except TypeError as e:
    print(e)
x = 5 if n < 3 else [1]
print(x < 7, x >= 5, 3 < x)
try:
    print([4] < x)
except TypeError as e:
    print(e)
t = [10, 20, 30, 40, 50]
i = 1 if n < 3 else [0]
print(t[i], t[i + 1] if n > 3 else t[i], list(range(i)), i * 3)
j = [2] if n > 3 else 2
try:
    print(t[j])
except TypeError as e:
    print(e)
for k in range(2):
    pass
for k in [[1, 2], [3]]:
    pass
print(k)
pairs = [(1, "a"), (2, "b")] if n < 3 else [5]
for p in pairs:
    print(p)
