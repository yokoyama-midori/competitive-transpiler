# 改行の変換（読み込みでは \r\n と \r が \n になる）と、read(n)
import os

path = "/tmp/competitive_transpiler_test_file_text_conversion.txt"
with open(path, "w") as f:
    f.write("a\r\nb\rc\n")
with open(path) as f:
    print(repr(f.read()))
with open(path, encoding="utf-8") as f:
    print(repr(f.read(3)), repr(f.read(1)), repr(f.read(10)), repr(f.read(1)))
with open(path) as f:
    print(f.readlines())
os.remove(path)
