# str。不変で、添字とスライスは新しい str を返す（ASCII のみ対応）
s = "Hello, World"
print(s, len(s), s[0], s[-1], s[7:], s[:5], s[::-1], s[::2])
print(s + "!", "ab" * 3, 3 * "xy")
print(s.upper(), s.lower(), "  pad  ".strip(), "  pad".lstrip(), "pad  ".rstrip() + "|")
words = "the quick  brown fox".split()
print(words, len(words), " ".join(words), "-".join(["a", "b", "c"]))
print("a,b,,c".split(","), "x".split(","))
print(s.replace("l", "L"), s.find("World"), s.find("zzz"), s.count("l"))
print(s.startswith("Hell"), s.endswith("x"), "World" in s, "q" in s)
print("abc" < "abd", "abc" == "abc", "b" > "a", "Z" < "a")
print(["it's", 'say "hi"', "tab\there", "nl\n", "back\\slash"])
print("12".isdigit(), "1a".isdigit(), "".isdigit())
t = ""
for ch in "abc":
    t = t + ch + "-"
print(t)
print(str(12), str(1.5), str(True), str([1, 2]), str(["a", "b"]))
print("x".join([]) == "", "".join(["a", "b"]), "a b".split(" "))
n = 0
for c in "hello":
    if c == "l":
        n += 1
print(n)
