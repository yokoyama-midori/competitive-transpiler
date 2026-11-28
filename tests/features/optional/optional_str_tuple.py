best_name = None
best_pair = None
for name, score in [("a", 3), ("b", 9), ("c", 5)]:
    if best_pair is None or score > best_pair[1]:
        best_name = name
        best_pair = (name, score)
print(best_name, best_pair, best_name.upper(), best_pair[0] + str(best_pair[1]))
src = None
for t in [(1, 2), (3, 4)]:
    src = t
print(src, src[0] + src[1])
word = None
for c in "hello":
    if c in "aeiou":
        word = c
        break
print(word, word is not None and word == "e")
