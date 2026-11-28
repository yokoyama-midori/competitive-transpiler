import random

random.seed(12345)
for _ in range(3):
    print(random.random())
random.seed(0)
print(random.random())
random.seed(2**40 + 7)
print(random.random())
random.seed(-5)
print(random.random())
