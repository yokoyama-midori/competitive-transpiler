class Base:
    def class_ref(self):
        return self.__class__

class Derived(Base):
    pass

class Other:
    pass

def make(flag):
    print("made")
    if flag:
        return Derived()
    return Base()

def describe(value):
    cls = value.class_ref()
    print(cls.__name__, cls is Base, cls is Derived, cls is not Other)
    print(type(value).__name__, type(value) is cls)

describe(make(False))
describe(make(True))
cls = make(True).__class__
print(cls is Derived, type(12).__name__, (12).__class__.__name__)
print(None.__class__.__name__)
print(type(12) is int, list is [].__class__)
print(None is cls, cls is not None)
