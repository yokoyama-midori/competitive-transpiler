# ユニオン型の値の arm に、Python が TypeError、AttributeError にする操作を使うと、実行時に、同じ例外になる
import sys

n = len(sys.argv)
v = [1, 2] if n > 3 else 5
try:
    print(len(v))
except TypeError as e:
    print(e)
try:
    print(v[0])
except TypeError as e:
    print(e)
try:
    v.append(3)
except AttributeError as e:
    print(e)
try:
    for item in v:
        print(item)
except TypeError as e:
    print(e)
u = [1] if n < 3 else 5
try:
    print(u + 1)
except TypeError as e:
    print(e)
q = "ab" if n < 3 else 5
try:
    print(q * 2, q - 1)
except TypeError as e:
    print(e)
print("done")
