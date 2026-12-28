seen = {print(i) for i in range(3)}
print(len(seen), None in seen)
counts = {(None, x): x + 1 for x in range(3)}
print(counts[None, 2])
