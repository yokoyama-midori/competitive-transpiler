# sys.stdin を反復して、残りの行を読む（input と readline で読んだ分は含まない）
import sys
from sys import stdin

first = input()
second = stdin.readline().strip()
for i, line in enumerate(sys.stdin):
    print(i, line.strip())
print(first, second)
print(list(sys.stdin))
