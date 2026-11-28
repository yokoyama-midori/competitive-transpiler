sets = [set(), {1}, {1, 2}, {2, 3}, {1, 2, 3}]
for a in sets:
    for b in sets:
        print(sorted(a), sorted(b), a == b, a != b, a < b, a <= b, a > b, a >= b)
print({1, 2}.issubset({1, 2, 3}), {1, 2, 3}.issuperset({4}), {1, 2, 3}.issuperset({1}), set().issubset({1}))
