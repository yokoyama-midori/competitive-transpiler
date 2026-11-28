s = "hello world"
print(s.startswith("he"), s.startswith("lo", 3), s.startswith("lo", 3, 4), s.startswith("lo", 3, 5), s.startswith(""))
print(s.endswith("ld"), s.endswith("lo", 0, 5), s.endswith("o", 0, 4), s.endswith("world", -5))
print(s.startswith(("x", "he")), s.startswith(("x", "y")), s.endswith(("ld", "zz")), s.endswith(("a", "b")))
