print(str(12), str(-5), str(0), str(1.5), str(-0.0), str(1e20), str(True), str(False), str(None))
print(str(["a", "b"]), str((1, "x")), str((1,)), str({"a": 1}), str({1, 2}), str([1, 2]))
print(str([[1], [2, 3]]), str({"a": [1, 2]}), str([(1, "a"), (2, "b")]), str({(1, 2): "t"}))
print(str(str(5)), str("quote's"), str('dq"x'), str("both'\""))
x = [1.0, 2.5, -0.5]
print(str(x), len(str(x)))
