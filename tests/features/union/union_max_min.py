# ユニオン型の値を、2 引数の max と min に渡す: arm ごとに比較して、型が合わない arm は TypeError
import sys
n = len(sys.argv)
v = 5 if n < 3 else "x"
print(max(3, v), min(v, 9))
try:
    w = "x" if n < 3 else 4
    print(max(3, w))
except TypeError as e:
    print(e)
try:
    print(min(w, 3))
except TypeError as e:
    print(e)
