import sys

print(sys.stdin.closed)
sys.stdin.close()
print(sys.stdin.closed)
sys.stdin.close()
try:
    sys.stdin.readline()
except ValueError:
    print('closed read')
try:
    sys.stdin.fileno()
except ValueError:
    print('closed fileno')
