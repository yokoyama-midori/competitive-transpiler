# ユニオン型の値の isinstance による場合分け: 当たる arm の型として、枝の中で使える
import sys


class A:
    def __init__(self):
        self.v = 1

    def get(self):
        return self.v


class B:
    def __init__(self):
        self.s = "s"

    def name(self):
        return self.s.upper()


n = len(sys.argv)
p = A() if n < 3 else B()
if isinstance(p, A):
    print(p.get(), p.v)
else:
    print(p.name())
if not isinstance(p, B):
    print(p.v + 1)
else:
    print(p.s)
q = A() if n > 3 else B()
if isinstance(q, A):
    print(q.get())
elif isinstance(q, B):
    print(q.name(), q.s + "!")
v = 5 if n < 3 else "x"
if type(v) is int:
    print(v + 1)
else:
    print(v + "!")


def describe(x):
    if isinstance(x, list):
        x.append(0)
        return sum(x), len(x)
    elif isinstance(x, str):
        return x.upper(), len(x)
    return x, 0


print(describe([3, 4]), describe("ab"), describe(7))

items = [[1, 2], "xyz", [5]]
for item in items:
    if isinstance(item, list):
        print(sum(item), max(item))
    else:
        print(item.upper(), "-".join([item, item]))

u = [3, 1, 2] if n < 3 else "text"
if isinstance(u, list):
    print(sum(u), max(u), sorted(u))
    u.append(4)
    print(u)
else:
    print(u.upper(), "-".join([u, u]))
w = 5 if n < 3 else "x"
if not isinstance(w, str):
    print(w * 2, abs(w), max(w, 3))
if isinstance(w, int):
    w = w + 1
print(w)
