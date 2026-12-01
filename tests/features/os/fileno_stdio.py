import os
import sys

get_input_fd = sys.stdin.fileno
source = get_input_fd()
target = sys.stdout.buffer.fileno()
os.write(target, os.read(source, 100))
