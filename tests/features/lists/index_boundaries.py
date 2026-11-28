# 添字の境界（0、n-1、-1、-n、n、-n-1）: 範囲内は、そのまま（負の添字は、末尾から）、範囲外は IndexError（読みと書きで、メッセージが違う）
from collections import deque

a = [10, 20, 30, 40]
n = len(a)
for i in (0, n - 1, -1, -n, n, -n - 1, 100, -100):
    try:
        print("get", i, a[i])
    except IndexError as e:
        print("get", i, "IndexError", e)
for i in (0, n - 1, -1, -n, n, -n - 1):
    try:
        a[i] = i
        print("set", i, a)
    except IndexError as e:
        print("set", i, "IndexError", e)

s = "hello"
for i in (0, 4, -1, -5, 5, -6):
    try:
        print("str", i, s[i])
    except IndexError as e:
        print("str", i, "IndexError", e)

b = b"abc"
for i in (0, 2, -1, -3, 3, -4):
    try:
        print("bytes", i, b[i])
    except IndexError as e:
        print("bytes", i, "IndexError", e)

d = deque([1, 2, 3])
for i in (0, 2, -1, -3, 3, -4):
    try:
        print("deque", i, d[i])
    except IndexError as e:
        print("deque", i, "IndexError", e)

# 空のリストと、1 要素
e = []
for i in (0, -1):
    try:
        print(e[i])
    except IndexError as ex:
        print("empty", i, ex)
one = [7]
print(one[0], one[-1])
try:
    one[1] = 0
except IndexError as ex:
    print("one", ex)
