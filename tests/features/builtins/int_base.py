print(int("101", 2), int("ff", 16), int("11", 2))
s = "777"
print(int(s, 8), int(s, base=10), int("  42  ", 10), int("z", 36))
b = bin(37)[2:]
print(int(b, 2), int("0xff", 16), int("-7f", 16), int("+12", 3))
