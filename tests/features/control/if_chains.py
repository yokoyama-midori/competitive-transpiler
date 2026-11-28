def grade(score):
    if score >= 90:
        return "A"
    elif score >= 80:
        return "B"
    elif score >= 70:
        return "C"
    elif score >= 60:
        return "D"
    else:
        return "F"


for s in [100, 90, 89, 80, 79, 70, 69, 60, 59, 0, -5]:
    print(s, grade(s))
n = 15
if n % 15 == 0:
    print("FizzBuzz")
elif n % 5 == 0:
    print("Buzz")
elif n % 3 == 0:
    print("Fizz")
else:
    print(n)
a = 5
b = 10
if a > 3:
    if b > 5:
        print("both")
    else:
        print("a only")
else:
    print("neither")
if a:
    pass
else:
    print("never")
