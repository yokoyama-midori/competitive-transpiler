def f(x, op=min):
    return op(x)

print(f(-3, abs))

def binary(a, b, op=abs):
    return op(a, b)

print(binary(3, 5, max))
