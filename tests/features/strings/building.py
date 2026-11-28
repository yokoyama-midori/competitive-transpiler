s = "abc"
t = s
s += "d"
print(s, t)
u = s
s = s + "e"
print(s, u)
parts = []
for i in range(5):
    parts.append(str(i * i))
print(",".join(parts), "".join(parts), len(parts))
r = ""
for c in "hello":
    r = c + r
print(r)
line = ""
for i in range(1, 4):
    line += str(i) + ("," if i < 3 else "")
print(line)
big = "x" * 100000
print(len(big), big[:3], big[-3:])
