# ファイルオブジェクトを、関数の引数、クラスの属性、リストの要素として使う。os.path.join と os.getcwd
import os


def dump(f, items):
    for x in items:
        print(x, file=f)


class Log:
    def __init__(self, path):
        self.f = open(path, "w")
        self.count = 0

    def add(self, s):
        self.f.write(s + "\n")
        self.count += 1

    def close(self):
        self.f.close()


base = os.path.join("/tmp", "competitive_transpiler_test_file_misc")
print(base, os.path.join("a", "b", "c"), os.path.join("a/", "b"), os.path.join("a", "/b"), os.path.join("a", ""))
print(os.getcwd().startswith("/"))
with open(base, "w") as g:
    dump(g, [1, 2, 3])
lg = Log(base + "_log")
lg.add("x")
lg.add("y")
lg.close()
print(lg.count, lg.f.closed, lg.f.name == base + "_log")
files = [open(base), open(base + "_log")]
print([f.read() for f in files])
print(sorted(line.strip() for line in open(base)))
for f in files:
    f.close()
os.remove(base)
os.unlink(base + "_log")
print(os.path.exists(base), os.path.exists(base + "_log"))
