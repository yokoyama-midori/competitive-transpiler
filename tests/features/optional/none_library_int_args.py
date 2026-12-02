import math
import random

def none_value():
    print('evaluated')
    return None

try:
    print(math.isqrt(none_value()))
except TypeError as e:
    print(type(e).__name__, str(e))
try:
    print(random.randint(1, none_value()))
except TypeError as e:
    print(type(e).__name__, str(e))
