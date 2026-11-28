from collections import Counter

c = Counter("zzyyxxwv")
print(c.most_common())
print(c)
print(Counter("b" * 2 + "a" * 2 + "c").most_common(2))
