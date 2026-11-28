a, b, c = 3, 2.5, "x"
print("{} {} {}".format(a, b, c))
print("{0}-{1}-{0}".format(a, c))
print("{name}={value}".format(name="n", value=a))
print("{:.2f} {:>6} {:<4}| {:^5}| {:05d}".format(b, c, c, c, a))
print("{0:08.3f} {1:x} {1:#b} {2!r}".format(b, 255, c))
print("{{}} {{{}}}".format(a), "no fields".format(), "{:,}".format(1234567))
print("{} and {}".format(True, None), "{:d}".format(True))
print("a{}b".format(["l", "m"]), "{}".format((1, "t")), "{}".format([1, 2]))
