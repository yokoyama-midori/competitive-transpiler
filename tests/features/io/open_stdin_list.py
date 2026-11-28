rows = list(open(0))
print(len(rows), rows[0].strip(), rows[-1].strip())
w = [r.split() for r in rows]
print(w)
