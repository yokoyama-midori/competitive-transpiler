# enumerate の start= キーワード引数（yukicoder no0679 など）
for i, d in enumerate([10, 20], start=1):
    print(i, d)
print(list(enumerate("ab", start=5)), list(enumerate([1], start=-2)), list(enumerate([7, 8])), list(enumerate([7], 3)))
for i, (a, b) in enumerate(zip([1, 2], "xy"), start=3):
    print(i, a, b)
