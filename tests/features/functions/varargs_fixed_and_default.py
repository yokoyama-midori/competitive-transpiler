def g(a, b=2, *rest):
    return a, b, rest


print(g(1))
print(g(1, 3))
print(g(1, 3, 4, 5))
print(g(b=9, a=0))
