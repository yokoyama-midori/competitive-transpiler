# ユニオン型の値（クラスのインスタンスの arm など）の属性の読み書きと、タプルの展開
import sys


class A:
    def __init__(self):
        self.v = 1
        self.tag = "a"


class B:
    def __init__(self):
        self.v = "s"


n = len(sys.argv)
p = A() if n < 3 else B()
print(p.v)
p.v = 7 if n < 3 else "t"
print(p.v)
q = [1] if n < 3 else A()
try:
    print(q.v)
except AttributeError as e:
    print(e)
r = A() if n > 3 else B()
try:
    print(r.tag)
except AttributeError as e:
    print(e)

x = (1, 2) if n < 3 else [3, 4]
a, b = x
print(a, b)
y = (1, "s") if n < 3 else [3, 4]
c, d = y
print(c, d)
z = 5 if n < 3 else (1, 2)
try:
    e1, e2 = z
    print(e1, e2)
except TypeError as err:
    print(err)
w = (1, 2, 3) if n < 3 else (4, 5)
try:
    f, g = w
except ValueError as err:
    print(err)
for k in range(2):
    u = (k, "x") if k else [9, 8]
    m, o = u
    print(m, o)
rows = [(1, "a"), [2, "b"]]
for a, b in rows:
    print(a, b)
pairs = [(1, 2), 5] if n < 3 else []
try:
    for c, d in pairs:
        print(c, d)
except TypeError as e:
    print(e)
