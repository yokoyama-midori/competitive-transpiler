import random

random.seed(7)
a = list(range(10))
random.shuffle(a)
print(a)
words = ["x", "yy", "zzz"]
random.shuffle(words)
print(words)
print([random.choice(a) for _ in range(5)])
print([random.choice("abcdef") for _ in range(5)])
print([random.choice(words) for _ in range(4)])
one = [42]
random.shuffle(one)
print(one, random.choice(one))
