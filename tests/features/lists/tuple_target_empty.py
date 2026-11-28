stack = [(["a", "b"], 1), (["c"], 2)]
for i in range(3):
    t, s = stack.pop() if stack else ([], 0)
    print(i, t, s)

pairs = [([1], "x")]
a, b = pairs[0] if pairs else ([], "")
c, d = pairs[1] if len(pairs) > 1 else ([], "none")
print(a, b, c, d)
