class Animal:
    def __init__(self, name):
        self.name = name


class Dog(Animal):
    pass


class Cat(Animal):
    pass


class Other:
    pass


def classify(a):
    if isinstance(a, Dog):
        return "dog"
    if isinstance(a, (Cat, Other)):
        return "cat-or-other"
    return "animal"


zoo = [Dog("d"), Cat("c"), Animal("a")]
print([classify(a) for a in zoo], [type(a).__name__ for a in zoo])
a = zoo[0]
print(isinstance(a, Animal), isinstance(a, Dog), isinstance(a, Cat), isinstance(a, Other), isinstance(None, Animal))
mixed = [1, "two", 3.5, True, None]
for x in mixed:
    print(type(x).__name__, isinstance(x, int), isinstance(x, float), isinstance(x, str), isinstance(x, bool),
          isinstance(x, (list, tuple)), isinstance(x, dict), isinstance(x, (int, float)))
n = 5
print(isinstance(n, int), isinstance(n, str), isinstance(True, int), isinstance(n, bool), isinstance(2.5, (int, float)))
