e: list[int] = []
print(any(e), all(e), any([0, 0]), all([1, 1]), any([0, 1]), all([0, 1]), any([""]), all(["a"]))
print(any(x > 2 for x in range(5)), all(x < 5 for x in range(5)), any(c == "z" for c in "abc"), all(c.isdigit() for c in "123"))
print(any({0: 1}), all({0: 1}), any({1}), all({0}), any((0, 0, 1)), all((1, 2)), any(""))
print(any([0.0, 0.5]), all([0.1, 0.0]), any(not x for x in [1, 2, 0]))
