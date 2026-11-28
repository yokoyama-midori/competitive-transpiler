import random

random.seed(2024)
print(random.sample(range(100), 5))
print(random.sample([1, 2, 3, 4, 5], 5))
print(random.sample(range(1000), 30))
print(random.sample("abcdefgh", 3))
print(random.sample(list(range(10)), 0))
print(random.choices([1, 2, 3], k=6))
print(random.choices("ab", k=3))
print(random.choices(range(10)))
