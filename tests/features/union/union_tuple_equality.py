# ユニオン型の要素を持つ tuple と、ほかの tuple の比較（要素ごとに、arm の値で比べる）
for run in (1, 0):
    r = (11, run, run != 1 and "s" or "", 33)
    print(r)
    print(r == (11, run, "" if run == 1 else "s", 33), r != (11, run, "", 33), r == (11, run, 5, 33))
