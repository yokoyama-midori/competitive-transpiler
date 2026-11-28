# テキストファイルの書き込みと読み込み（open、write、writelines、read、readline、readlines、反復、close、with、print の file=）
import os

path = "/tmp/competitive_transpiler_test_file_write_read.txt"
f = open(path, "w")
print(f.write("alpha\nbeta\n"), f.closed)
f.write("gamma")
f.close()
print(f.closed)

with open(path) as g:
    print(repr(g.readline()))
    print(repr(g.read()))
    print(repr(g.read()), repr(g.readline()))
with open(path, "r") as g:
    print(g.readlines())
with open(path, "a") as g:
    g.writelines(["\n", "delta\n"])
for i, line in enumerate(open(path)):
    print(i, line.rstrip())
with open(path, "w") as g:
    print("via print", 1, 2.5, file=g)
    print("second", file=g, end="")
print(open(path).read() == "via print 1 2.5\nsecond")
print(os.path.exists(path), os.path.getsize(path))
os.remove(path)
print(os.path.exists(path))
