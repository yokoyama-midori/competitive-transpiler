print(",".join(["a", "b", "c"]), "".join(["a", "b"]), "-".join([]), "x".join(["only"]), ", ".join(["1", "2"]))
e: list[str] = []
print(f"{','.join(e)!r}")
words = "the quick brown fox".split()
print("_".join(words), " ".join(words[::-1]))
print("".join([c for c in "hello" if c != "l"]), "".join(sorted("banana")), "|".join(map(str, [1, 2, 3])))
