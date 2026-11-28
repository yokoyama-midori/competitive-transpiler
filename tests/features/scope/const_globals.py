# モジュール直下で 1 回だけ代入されるグローバルの定数（MOD、INF、EPS など）は、どこで使っても値が変わらない。
# 同じ名前を、ほかの場所で束縛する形（再代入、+=、global、for、引数、局所変数）では、書き換えた値が使われる
MOD = 10 ** 9 + 7
INF = 1 << 60
EPS = 1e-9
NEG = -5
SIZE = 3 * 4 + 1


def mul(a, b):
    return a * b % MOD


class Box:
    LIMIT = SIZE * 2

    def clip(self, x):
        return min(x, self.LIMIT) % MOD


def scaled(x, k=SIZE):
    return x * k


s = 1
for i in range(1, SIZE):
    s = mul(s, i + 1000000)
print(s, INF, EPS, NEG, SIZE)
print(Box().clip(10 ** 12), scaled(3), f"{MOD:,}", [MOD] * 2, (INF, NEG))
f = lambda x: x % MOD + SIZE
print(f(MOD + 5), -NEG ** 2, abs(NEG), range(SIZE)[-1], divmod(INF, MOD), pow(2, SIZE, MOD))

COUNT = 0


def bump():
    global COUNT
    COUNT += 1


for _ in range(5):
    bump()
print(COUNT)

LAST = 1
for i in range(3):
    LAST = LAST * 2 + i
print(LAST)

if SIZE > 5:
    FLAG = 10
else:
    FLAG = 20
print(FLAG)

TWICE = 1
TWICE = 2
print(TWICE)

AUG = 5
AUG += 1
print(AUG)

SHADOW = 7


def shadow(SHADOW):
    return SHADOW + 1


def local_shadow():
    SHADOW = 100
    return SHADOW


print(shadow(1), local_shadow(), SHADOW)

for NAMED in range(3):
    pass
print(NAMED)

A, B = 3, 4
print(A * B)
