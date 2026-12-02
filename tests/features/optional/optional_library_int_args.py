import math
import random

def value(flag):
    if flag:
        return 4
    return None

for flag in [True, False]:
    x = value(flag)
    try:
        print('randint', random.randint(x, x))
    except TypeError as e:
        print('randint', type(e).__name__)
    try:
        print('isqrt', math.isqrt(x))
    except TypeError as e:
        print('isqrt', type(e).__name__)
    try:
        print('gcd', math.gcd(x, 12))
    except TypeError as e:
        print('gcd', type(e).__name__)
