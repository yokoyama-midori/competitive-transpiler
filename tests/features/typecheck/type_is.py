from collections import defaultdict


class Animal:
    pass


class Dog(Animal):
    pass


def is_int_k(x):
    return "int" if type(x) is int else "no"


def is_str_k(x):
    return "str" if type(x) == str else "no"


def is_list_k(x):
    return "list" if type(x) is list else "no"


def is_bool_k(x):
    return "bool" if type(x) is bool else "no"


def is_int_not_bool(x):
    return type(x) is int and type(x) is not bool


print(is_int_k(1), is_str_k("a"), is_list_k([1]), is_bool_k(True), is_int_k(7), is_int_not_bool(3))
a = 3
b = "s"
c = [1, 2]
d = {1: 2}
e = (1, 2)
f = 1.5
g = True
print(type(a) is int, type(a) is not int, type(a) == float, type(b) == str, type(c) is list, type(d) is dict, type(e) is tuple)
print(type(f) is float, type(g) is bool, type(g) is int, int is type(a), type(a) != str)
animal = Animal()
dog = Dog()
print(type(animal) is Animal, type(dog) is Animal, type(dog) is Dog, isinstance(dog, Animal))
mixed = [1, "x", 2.5, True, 3]
counts = {"int": 0, "str": 0, "float": 0, "bool": 0}
for v in mixed:
    if type(v) is int:
        counts["int"] += 1
    elif type(v) is str:
        counts["str"] += 1
    elif type(v) is float:
        counts["float"] += 1
    elif type(v) is bool:
        counts["bool"] += 1
print(counts)
dd = defaultdict(int)
print(type(dd) is dict, type(dd) is not dict)
