# ファイルを開く、読み書きするときの例外（メッセージは CPython と同じ）
import os

try:
    open("/tmp/competitive_transpiler_no_such_dir/x.txt")
except FileNotFoundError as e:
    print("fnf", e)
try:
    open("/tmp")
except IsADirectoryError as e:
    print("isdir", e)
f = open("/dev/null")
f.close()
try:
    f.read()
except ValueError as e:
    print(e)
with open("/dev/null", "w") as w:
    try:
        w.read()
    except OSError as e:
        print("write-only")
try:
    os.remove("/tmp/competitive_transpiler_no_such_file")
except FileNotFoundError as e:
    print(e)
