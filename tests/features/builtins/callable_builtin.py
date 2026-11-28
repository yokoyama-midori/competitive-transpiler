# callable(x): 関数、クラス、lambda は真。数値、文字列、リスト、クラスのインスタンス（__call__ なし）は偽
def f(x):
    return x


class A:
    pass


class B:
    def __call__(self):
        return 1


g = lambda: 0
print(callable(f), callable(A), callable(g), callable(len), callable(int))
print(callable(3), callable("s"), callable([1]), callable(A()), callable(B()), callable(None))
