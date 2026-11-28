# reversed(str): 1 文字ずつの文字列を、逆順に取り出す（yukicoder no0436、no3053、no3382 由来）
s = "abc123"
print("".join(reversed(s)), list(reversed("xyz")), [int(c) for c in reversed("123")], list(map(int, reversed("45"))))
for c in reversed("hey"):
    print(c, end="")
print()
print(len(list(reversed(""))) if False else 0, "".join(reversed(s[1:4])), sum(int(d) for d in reversed("987")))
