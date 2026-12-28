from sys import stdin as reader, stdout

if not __debug__:
    reader = open('unused.in')
    stdout = open('unused.out', 'w')


def solve():
    stdout.write('read: ' + repr(reader.readline()) + '\n')


solve()
