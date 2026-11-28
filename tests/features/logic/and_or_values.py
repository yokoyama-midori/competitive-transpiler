print(0 or 5, 3 or 5, 0 and 5, 3 and 5, 0 or 0, 3 and 4 and 5, 0 or 0 or 7, 1 and 0 and 2)
print("" or "x", "a" or "x", "" and "x", "a" and "x", "" or "", "a" and "b" or "c")
print(0.0 or 2.5, 1.5 and 2.5, 0.0 and 1.0, 0.0 or 0.0)
a: list[int] = []
print(a or [9], [1] or [9], a and [9], [1] and [9], a or a)
print(True and False, False or True, True and True and False, False or False or True)
print((1 and 2) + (0 or 3), ("a" or "b") + ("" or "c"))
name = ""
print("anonymous" if not name else name, name or "default", (name or "x") + "!")
