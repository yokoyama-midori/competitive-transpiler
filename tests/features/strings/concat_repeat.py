a = "ab"
b = "cd"
print(a + b, a + "", "" + b, a + b + a, a * 0, a * 1, a * 3, 3 * a, 0 * a, -1 * a, "" * 5)
s = ""
for i in range(5):
    s += str(i)
print(s, s + s, len(s * 100))
t = "-" * 10
print(t, f"[{'=' * 3}]")
