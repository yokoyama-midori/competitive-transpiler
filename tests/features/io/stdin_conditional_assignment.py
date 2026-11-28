# sys.stdin = 新しい入力 if 条件 else sys.stdin: 条件が偽なら、何も変わらない
import os
import sys

path = "/tmp/competitive_transpiler_test_stdin_conditional.txt"
with open(path, "w") as f:
    f.write("from file\n")
local = len(sys.argv) > 5
sys.stdin = open(path) if local else sys.stdin
print(input())
local = True
sys.stdin = sys.stdin if not local else open(path)
print(input())
os.remove(path)
