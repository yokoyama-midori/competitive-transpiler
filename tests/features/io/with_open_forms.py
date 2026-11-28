# with open(...) の形: 本体からの return、複数の項目、本体で例外が起きても閉じる、as を省く形
import os

path = "/tmp/competitive_transpiler_test_with_open_forms.txt"
with open(path, "w") as f:
    f.write("first\nsecond\n")


def first_line(p):
    with open(p) as f:
        return f.readline()


def two(p):
    with open(p) as a, open(p) as b:
        return a.readline(), b.read()


print(repr(first_line(path)))
print(two(path))
try:
    with open(path) as g:
        raise ValueError("boom")
except ValueError as e:
    print(e, g.closed)
with open(path):
    print("no as")
for i in range(2):
    with open(path) as h:
        if i == 0:
            continue
        print(i, h.readline().strip())
try:
    with open("/tmp/competitive_transpiler_no_such_dir/x") as k:
        print("unreachable")
except FileNotFoundError as e:
    print("FileNotFoundError")
os.remove(path)
