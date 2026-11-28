import random

random.seed(99)
for k in (0, 1, 7, 31, 32, 33, 40, 62):
    print(k, random.getrandbits(k))
