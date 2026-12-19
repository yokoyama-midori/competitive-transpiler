# A union with an empty-container arm is converted when stored in a tuple
# (simplified from Aizu p01697 and p01963).

def int_or_set():
    pairs = []
    for i in range(2):
        value = 0
        pairs.append((value, i))
    results = []
    for i in range(2):
        value = set()
        value.add(i)
        def contains_one():
            return 1 in value
        results.append(contains_one())
    return pairs, results

def dict_or_set():
    base = {}
    base[1] = {}
    base[1][2] = 3
    *items, = base.items()
    items.append((2, set()))
    out = []
    for key, value in items:
        out.append((key, value, key))
    return out

print(int_or_set())
print(dict_or_set())
