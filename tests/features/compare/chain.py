calls = 0


def mid():
    global calls
    calls += 1
    return 5


print(1 < mid() < 10, calls)
print(10 < mid() < 20, calls)
print(1 < 2 < 3, 3 > 2 > 1 > 0, 1 < 3 < 2, 1 == 1 != 2, 5 >= 5 > 4 <= 4)
for x in [-1, 0, 5, 9, 10, 11]:
    print(x, 0 <= x < 10, 0 < x <= 10, x < 0 or x >= 10)
a = 3
b = 3
c = 3
print(a == b == c, a < b == c, a <= b <= c, a != b != c)
