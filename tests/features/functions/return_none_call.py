# None を返す関数の呼び出しや print の値を、return で返す（return print(x)、return g(x)、lambda: print(...)。yukicoder no2786、no2871、no3787 由来）
def g(x):
    print(x)
def f(x):
    return g(x)
def p(x, flag):
    if flag:
        return print("flag", x)
    return print(x, flush=True)
class C:
    def st(self, x):
        return print(x, flush=True)
    def yes(self):
        return self.st("Yes")
f(1)
p(2, True)
p(3, False)
C().yes()
C().st("x")

yes = lambda: print("yes"); Yes = lambda: print("Yes")
def main2():
    n = 3
    say = lambda s: print(s)
    say("hi")
    Yes()
main2()
