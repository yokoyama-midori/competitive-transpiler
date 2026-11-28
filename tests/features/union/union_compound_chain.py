# ユニオン型の複合代入（変数、添字、属性）、連鎖した比較、ord、int、abs などに、arm が合わない場合
import sys

n = len(sys.argv)
x = 5 if n < 3 else "ab"
x += 1
print(x)
a = [1, "k"] if n < 3 else [2, 3]
a[0] += 4
a[1] = a[1] if n > 3 else "z"
print(a)
y = 3 if n < 3 else [1]
print(0 <= y < 10, 1 < y <= 3)
z = "a" if n < 3 else 7
print(ord(z), z * 2)
w = "5" if n < 3 else [1]
print(int(w) + 1, float(w))
u = 5 if n > 3 else "c"
try:
    print(ord(u), u + "!")
except TypeError as e:
    print(e)
u2 = 5 if n < 3 else "c"
try:
    print(ord(u2))
except TypeError as e:
    print(e)
v = 4 if n < 3 else "s"
try:
    print(chr(v + 61), abs(v - 9))
except TypeError as e:
    print(e)
m = [-1, 2] if n < 3 else (2, "q")
print(abs(m[0]), m[1] ** 2)
