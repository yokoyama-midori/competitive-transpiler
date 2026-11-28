import sys

print("out")
print("to stderr", file=sys.stderr)
print("also", 1, 2, sep=",", file=sys.stderr, flush=True)
print("still stdout", file=sys.stdout)
sys.stderr.write("written\n")
print("end")
