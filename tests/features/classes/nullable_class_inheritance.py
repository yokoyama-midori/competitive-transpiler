class Base:
    def value(self):
        return 1


class Child(Base):
    def value(self):
        return 2


items = [Base(), Child(), None, 3]
for item in items:
    print(isinstance(item, Base), isinstance(item, Child), type(item) is Base, type(item) is Child)
