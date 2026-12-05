import io
import sys

sys.stdin = io.StringIO("before\n")
reader = __import__("sys").stdin.readline
sys.stdin = io.StringIO("after\n")
print(repr(reader()), repr(__import__("sys").stdin.readline()))
sys.stdin = sys.__stdin__
