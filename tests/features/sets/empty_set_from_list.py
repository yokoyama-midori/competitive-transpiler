# set([]) は、空の集合（要素の型は、あとで決まる）
ans = set([])
for w in "abca":
    ans.add(w)
print(sorted(ans))
nums = set([])
for i in range(3):
    nums.add(i * i)
print(sorted(nums), len(nums))
