# dict の使い方いろいろ: 数え上げ、タプルのキー、入れ子、グループ化、内包表記
counts = {}
for ch in "mississippi":
    if ch in counts:
        counts[ch] += 1
    else:
        counts[ch] = 1
print(counts)
print(sorted(counts.items()), sorted(counts.items(), reverse=True)[0])
grid = {(0, 0): "a", (0, 1): "b", (1, 0): "c"}
print(grid[(0, 1)], (1, 1) in grid, len(grid))
grid[(1, 1)] = "d"
print(sorted(grid))
groups = {}
for w in ["apple", "avocado", "banana", "blueberry", "cherry"]:
    groups.setdefault(w[0], []).append(w)
print(groups)
nested = {"x": {"y": 1}}
nested["x"]["z"] = 2
nested["w"] = {}
nested["w"]["v"] = 3
print(nested)
flags = {1: True, 2: False}
flags[3] = flags[1] and not flags[2]
print(flags)
inverse = {v: k for k, v in {"a": 1, "b": 2}.items()}
print(inverse)
squares = {i: i * i for i in range(5) if i % 2 == 0}
print(squares, sum(squares.values()), max(squares), min(squares.values()))
lists = {}
lists["a"] = []
lists["a"].append(1.5)
lists["a"].append(2.5)
print(lists, sum(lists["a"]))
word_len = {w: len(w) for w in ["hi", "there"]}
print(word_len, sorted(word_len.values()))
total = 0
for k, v in word_len.items():
    total += v
print(total)
