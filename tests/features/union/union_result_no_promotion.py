# ユニオン型の操作の結果が、arm によって int か float のとき、値は、そのまま（int は int のまま）
import sys

n = len(sys.argv)
u = [1, 2] if n < 3 else (1.5, 2.5)
print(u[0], u[1] + 1, u[-1] * 2)
v = [1, 2] if n > 3 else (1.5, 2.5)
print(v[0], v[1] + 1, v[-1] * 2)
x = [True, False] if n < 3 else (1, 2)
print(x[0], x[1] + 1)
