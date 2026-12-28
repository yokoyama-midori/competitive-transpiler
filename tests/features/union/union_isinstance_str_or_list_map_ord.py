# An argument accepting str or list[int], with list(map(ord, seq)) in
# an isinstance branch (passing union-type elements to ord)
class H:
    def __init__(self, seq):
        if isinstance(seq, str):
            self.s = seq = list(map(ord, seq))
        else:
            self.s = seq
        self.n = len(seq)


h1 = H("abc")
h2 = H([1, 2, 3])
print(h1.s, h2.s, h1.n)
