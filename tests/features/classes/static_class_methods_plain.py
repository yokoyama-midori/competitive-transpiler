class MathUtil:
    calls = 0

    @staticmethod
    def gcd(a, b):
        while b:
            a, b = b, a % b
        return a

    @staticmethod
    def square(x):
        return x * x

    @classmethod
    def describe(cls):
        return "MathUtil"


class Account:
    interest = 5

    def __init__(self, owner, balance):
        self.owner = owner
        self.balance = balance

    @classmethod
    def empty(cls, owner):
        return cls(owner, 0)

    @classmethod
    def with_bonus(cls, owner, amount):
        acc = cls(owner, amount)
        acc.balance += cls.interest
        return acc

    @staticmethod
    def is_valid(balance):
        return balance >= 0

    def show(self):
        return f"{self.owner}:{self.balance}"


print(MathUtil.gcd(12, 18), MathUtil.square(7), MathUtil.describe())
a = Account.empty("ann")
b = Account.with_bonus("bob", 100)
print(a.show(), b.show(), Account.is_valid(b.balance), Account.is_valid(-1), b.is_valid(3))
