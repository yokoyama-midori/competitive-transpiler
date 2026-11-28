name = "py"
n = 3
f = 2.5
b = True
lst = [1, 2]
d = {"k": 1}
print(f"{name}={n}", f"{f} {n * 2} {lst}", f"{'q'!r}", f"plain")
print(f"{n}{n}", f"[{name}]", f"{b} {None}", f"{d} {(1, 'a')}")
print(f"{{literal}} {n} {{{n}}}", f"{name!r} {name!s}", f"{n + 1} {n - 1} {n * n}")
print(f"{'a' if n > 2 else 'b'}", f"{len(lst)}", f"{lst[0]}-{lst[-1]}", f"{name.upper()}")
print(f"", f"{name}", f"{name}{name}", f"a{n}b{n}c")
print(f"{1 + 2}", f"{3.0}", f"{-n}", f"{1e20}", f"{0.1 + 0.2}", f"{10 ** 3}")
