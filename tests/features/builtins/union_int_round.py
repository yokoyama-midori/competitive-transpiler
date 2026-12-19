# int() and round() on numeric/string union values, including
# round(x, ndigits), int(x, base), and use as function values.


def value(kind):
    if kind == 0:
        return True
    if kind == 1:
        return 7
    if kind == 2:
        return 2.5
    return "12"


for kind in range(4):
    x = value(kind)
    print(int(x))
    try:
        print(round(x))
    except TypeError as e:
        print(type(e).__name__, str(e))

xs = [True, 7, 2.5, "12"]
print(list(map(int, xs)))

ys = [True, 7, 2.5]
print(list(map(round, ys)))
try:
    print(list(map(round, xs)))
except TypeError as e:
    print(type(e).__name__, str(e))

for kind in range(3):
    x = value(kind)
    print(round(x, 1), round(x, 0), round(x, -1))


def text_or_int(kind):
    if kind == 0:
        return "101"
    return 5


for kind in range(2):
    x = text_or_int(kind)
    try:
        print(int(x, 2))
    except TypeError as e:
        print(type(e).__name__, str(e))
