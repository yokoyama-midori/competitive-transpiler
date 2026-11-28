s = {3, 1, 2}
for x in sorted(s):
    print(x, end=" ")
print()
total = 0
for x in s:
    total += x
print(total)
count = 0
for x in {1, 2, 3, 1}:
    count += 1
print(count)
print(sorted(s), list(sorted(s, reverse=True)), min(s), max(s), sum(s), len(s), any(s), all(s))
print(sorted([x * 2 for x in s]), sorted(set([x % 2 for x in s])))
words = {"pear", "apple", "fig"}
print(sorted(words), sorted(words, reverse=True), max(words), min(words), sorted([w.upper() for w in words]))
