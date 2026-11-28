import random
from random import randint, randrange

random.seed(1)
print([randint(1, 6) for _ in range(10)])
print([randrange(10) for _ in range(10)])
print([randrange(3, 20) for _ in range(10)])
print([randrange(0, 100, 7) for _ in range(10)])
print([randrange(50, 0, -3) for _ in range(10)])
print([randint(0, 1) for _ in range(20)])
print(randint(5, 5), randrange(7, 8))
print(randint(0, 10**12), randint(-10**15, 10**15))
print(randint(0, 2**61))
