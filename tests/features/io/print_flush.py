print("a", flush=True)
print("b", "c", sep="-", end="!\n", flush=True)
x = False
print("d", flush=x)
print(*[1, 2, 3], flush=True)
