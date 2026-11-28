s = "hello world"
for p in ["", "h", "hello", "hello world", "hello world!", "world", "x"]:
    print(f"{p!r}", s.startswith(p), s.endswith(p))
print("".startswith(""), "".endswith(""), "a".startswith("ab"), "ab".endswith("b"))
