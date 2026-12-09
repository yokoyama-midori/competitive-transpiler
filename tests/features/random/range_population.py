import random

random.seed(7)
r = range(1 << 30)
print(random.sample(r, 3))
print(random.choice(range(5, 1 << 30, 7)))
print(random.choices(r, k=3))
