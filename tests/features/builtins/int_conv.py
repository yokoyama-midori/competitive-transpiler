print(int(5), int(-5), int(True), int(False), int(3.7), int(-3.7), int(0.999), int(-0.001), int(1e15), int(2.5e9))
for s in ["0", "-0", "+0", "12", "-12", "+12", "  7  ", "\t8\n", "0012", "-00", "1_2", "1234567890123"]:
    print(f"{s!r}", int(s))
print(int(int("7") * 1.0), int(str(42)), int("9" * 18))
