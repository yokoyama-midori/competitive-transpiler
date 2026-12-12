# reversed(str) yields the characters of a string in reverse order
s = "abc123"
print("".join(reversed(s)), list(reversed("xyz")), [int(c) for c in reversed("123")], list(map(int, reversed("45"))))
for c in reversed("hey"):
    print(c, end="")
print()
print(len(list(reversed(""))) if False else 0, "".join(reversed(s[1:4])), sum(int(d) for d in reversed("987")))
