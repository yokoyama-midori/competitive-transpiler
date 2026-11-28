# インポートしても使われない標準ライブラリは、取り除いても、動作が変わらない
import gc
import inspect
import threading as th
import types, zlib
from statistics import mean, median
import math

print(math.floor(2.5))


def f(x):
    import logging
    return x + 1


print(f(1))
