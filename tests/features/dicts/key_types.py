di = {1: "a", 2: "b", -1: "n", 0: "z"}
print(di[1], di[-1], di[0], 2 in di, 3 in di)
ds = {"": 1, "a": 2, "ab": 3, " ": 4}
print(ds[""], ds[" "], ds["ab"])
db = {True: "t", False: "f"}
print(db[True], db[False], db)
df = {1.5: "x", -0.5: "y", 0.0: "z"}
print(df[1.5], df[-0.5], df[0.0], df)
dt = {(1, 2): "p", (2, 1): "q"}
print(dt[(1, 2)], dt[(2, 1)])
dl = {}
dl[1] = [1, 2]
dl[2] = []
dl[2].append(5)
print(dl)
dd = {"outer": {"inner": 1}}
dd["outer"]["x"] = 2
print(dd)
