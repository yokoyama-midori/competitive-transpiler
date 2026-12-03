def double(x):
    return x * 2

def binary_user(a, b, op=double):
    return op(a, b)

print(binary_user(3, 5, max))
