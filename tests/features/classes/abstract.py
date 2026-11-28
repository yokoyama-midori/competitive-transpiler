from abc import ABC, abstractmethod


class Animal(ABC):
    @abstractmethod
    def sound(self):
        pass

    def speak(self):
        return self.sound() * self.times()

    def times(self):
        return 2


class Dog(Animal):
    def sound(self):
        return "woof"


class Cat(Animal):
    def sound(self):
        return "meow"

    def times(self):
        return 3


for a in [Dog(), Cat()]:
    print(a.speak())
