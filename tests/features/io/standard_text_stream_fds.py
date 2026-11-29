import os
import sys

sys.stdin, sys.stdout = None, None
data = os.read(0, 5)
os.write(1, data)
