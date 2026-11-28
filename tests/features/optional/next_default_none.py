it = iter([10, 20])
print(next(it, None), next(it, None), next(it, None))
words = iter(["a", "b"])
w = next(words, None)
while w is not None:
    print(w, end=" ")
    w = next(words, None)
print()
