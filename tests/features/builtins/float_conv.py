print(float(3), float(-3), float(True), float(0), float(10 ** 15), float("3"), float(" 2.5 "), float("-1e2"), float("1e400"))
for s in ["0", "-0", "0.0", "-0.0", "1", ".5", "5.", "1e0", "1E+2", "1e-2", "00.50", "1_0.0_1"]:
    print(f"{s!r}", float(s))
