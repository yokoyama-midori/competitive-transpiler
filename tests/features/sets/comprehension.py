print(sorted({x * x for x in range(5)}), sorted({x % 3 for x in range(10)}), sorted({c for c in "hello"}))
print(sorted({(i, j) for i in range(2) for j in range(2)}), sorted({x for x in range(10) if x % 2}))
print(len({x % 5 for x in range(100)}), sorted({len(w) for w in ["a", "bb", "cc", "ddd"]}))
print(sorted({a + b for a in range(3) for b in range(3)}))
