import random

x = [random.randint(1, 6) for _ in range(100)]
print(len(x), min(x) >= 1, max(x) <= 6)
y = list(range(20))
random.shuffle(y)
print(sorted(y) == list(range(20)))
print(len(random.sample(range(50), 10)), random.choice([7]))
