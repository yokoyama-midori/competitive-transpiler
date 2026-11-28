for x in [-5, 0, 5, 50]:
    print(x, "neg" if x < 0 else "zero" if x == 0 else "small" if x < 10 else "big")
    print(x if x > 0 else -x, [x] if x else [], (x, "p") if x > 0 else (0, "n"))
a = 1
b = 2
print(a if a > b else b, (a if a < b else b) + 1)
print(len([1, 2] if a else [1]), max(1 if a else 2, 3))
print("yes" if [] else "no", "yes" if [0] else "no", "yes" if "" else "no")
