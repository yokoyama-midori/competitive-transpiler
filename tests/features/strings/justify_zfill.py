s = "ab"
print(s.rjust(5), s.ljust(5) + "|", s.center(6) + "|", s.center(5) + "|", s.rjust(5, "*"), s.ljust(5, "-"), s.center(7, "."))
print(s.rjust(1), s.ljust(2), s.center(0), "".rjust(3, "0"))
print("42".zfill(5), "-42".zfill(5), "+42".zfill(5), "abc".zfill(2), "".zfill(3))
