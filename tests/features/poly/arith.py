n = int(input())
x = n if n > 0 else "neg"
print(x + 1, x * 2, x - 1, x > 3, x == 5, x != 5, -x)
print(x / 2, x // 2, x % 3, x ** 2)
y = x
if y:
    print("truthy")
print(not y, y and 10, y or 20)
