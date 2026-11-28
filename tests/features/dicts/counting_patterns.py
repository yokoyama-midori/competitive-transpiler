text = "the quick brown fox jumps over the lazy dog the end"
counts = {}
for w in text.split():
    counts[w] = counts.get(w, 0) + 1
print(counts)
print(sorted(counts.items()))
best = ""
best_n = 0
for w in counts:
    if counts[w] > best_n:
        best = w
        best_n = counts[w]
print(best, best_n)
by_len = {}
for w in text.split():
    by_len.setdefault(len(w), []).append(w)
print(by_len)
first = {}
for i, w in enumerate(text.split()):
    if w not in first:
        first[w] = i
print(first)
chars = {}
for ch in "mississippi":
    chars[ch] = chars.get(ch, 0) + 1
print(chars, sorted(chars.values()), sum(chars.values()))
inv = {}
for k, v in counts.items():
    inv.setdefault(v, []).append(k)
print(inv)
seen = {}
for x in [3, 1, 3, 2, 1, 3]:
    if x in seen:
        seen[x] += 1
    else:
        seen[x] = 1
print(seen)
