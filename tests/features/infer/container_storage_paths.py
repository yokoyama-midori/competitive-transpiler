rows = [[1, 2]]
index, row = 0, rows[0]
row[index] = 1.5
print(rows)

lookup = {0: 1}
lookup[1] = 0.5
print(lookup)

words = ["item"]
joined = [0] + words
extended = [1]
extended.extend(words)
words.append("later")
print(joined, extended, words)
