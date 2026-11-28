from random import randrange, random, seed as random_seed, shuffle, randint

random_seed(3)
p = list(range(5))
shuffle(p)
print(p, randrange(100), randint(1, 100), random())
