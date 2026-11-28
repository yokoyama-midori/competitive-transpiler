# None（None を返す関数の値を含む）と、ほかの型の値の == と !=
def f():
    print("f")


def g():
    return []


x = f()
y = g()
print(x != y, x == y, x == x, x != 3, y == None, 3 == x, "a" != x)
