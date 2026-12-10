from types import GeneratorType, FunctionType
import types


def gen():
    yield 1


def plain():
    return 1


print(isinstance(gen(), GeneratorType), type(gen()) is GeneratorType)
print(isinstance(map(int, [1, 2]), GeneratorType), type(map(int, [1])) is GeneratorType)
print(isinstance(iter([1, 2]), GeneratorType))
print(isinstance(1, GeneratorType), type("s") is GeneratorType)
print(isinstance(gen, FunctionType), isinstance(lambda: 1, FunctionType), type(plain) is FunctionType)
plain_as_value = plain
print(plain_as_value(), isinstance(1, FunctionType), type(plain_as_value) is FunctionType)
genexp = (x for x in range(2))
print(isinstance(genexp, GeneratorType))
print(isinstance(gen(), types.GeneratorType))


