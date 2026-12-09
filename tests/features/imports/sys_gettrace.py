import sys
from sys import gettrace

print(sys.gettrace())
print(gettrace() is None)
