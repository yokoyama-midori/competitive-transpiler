import os
import sys

path = '/tmp/competitive-transpiler-fileno-test.txt'
f = open(path, 'w')
fd = f.fileno()
print(fd >= 0, os.fstat(fd).st_size)
sys.stdout = f
same = sys.stdout.fileno() == fd
sys.stdout = sys.__stdout__
print(same)
f.close()
try:
    f.fileno()
except ValueError as e:
    print(type(e).__name__, str(e))
try:
    sys.stdout = f
    sys.stdout.fileno()
except ValueError as e:
    sys.stdout = sys.__stdout__
    print(type(e).__name__, str(e))
os.remove(path)
