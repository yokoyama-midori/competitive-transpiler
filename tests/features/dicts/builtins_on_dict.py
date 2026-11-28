d = {"b": 2, "a": 3, "c": 1}
print(min(d), max(d), len(d), sorted(d), list(d), any(d), all(d))
print(min(d.values()), max(d.values()), sum(d.values()), sorted(d.values()), any(d.values()), all(d.values()))
print(sorted(d.items()), min(d.items()), max(d.items()), sorted(d.keys(), reverse=True))
z = {0: False, 1: True}
print(any(z.values()), all(z.values()), any(z), all(z))
