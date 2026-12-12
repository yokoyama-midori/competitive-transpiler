# sys.argv: with no arguments its length is 1 (argv[0] differs between CPython and the generated C++, so it is not printed)
import sys
print(len(sys.argv), "LOCAL_DEBUG" in sys.argv, len(sys.argv) == 2)
args = sys.argv
print(len(args), type(args[0]) is str, sys.argv[1:])
if len(sys.argv) > 1:
    print(sys.argv[1])
