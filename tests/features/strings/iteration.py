s = "hello"
for c in s:
    print(c, end="|")
print()
for i, c in enumerate(s):
    print(i, c, end=";")
print()
for a, b in zip(s, s[1:]):
    print(a + b, end=" ")
print()
print(list(s), sorted(s), set(s) == {"h", "e", "l", "o"}, len(set(s)))
print("".join(sorted(s)), "".join([c.upper() for c in s]), [c for c in s if c != "l"])
vowels = 0
for ch in "education":
    if ch in "aeiou":
        vowels += 1
print(vowels)
print(max(s), min(s), sorted(s, reverse=True), "".join(sorted(set(s))))
count = {}
for ch in s:
    count[ch] = count.get(ch, 0) + 1
print(count)
