import io
from io import BytesIO, IOBase
import sys

# sys.stdin = io.StringIO("1 2")
n = int(sys.stdin.readline())
print(n * 2)
