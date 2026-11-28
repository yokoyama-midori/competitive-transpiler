# クラスの __int__、__float__、__bool__、__index__ を、int()、float()、bool()、組み込みの関数が呼ぶ
class Money:
    def __init__(self, cents):
        self.cents = cents

    def __int__(self):
        return self.cents // 100

    def __float__(self):
        return self.cents / 100

    def __bool__(self):
        return self.cents != 0


m = Money(1250)
print(int(m), float(m), bool(m), bool(Money(0)))
print(int(m) + 1, float(m) * 2, "yes" if m else "no")
