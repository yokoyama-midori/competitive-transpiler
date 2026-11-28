n = 7
total = 0

for a, b in [(1, 2), (3, 4)]:
    def func(p, x, y):
        return p * p < n * (p * x + y) + 1

    total += sum(1 for p in range(10) if func(p, a, b))
print(total)

if n > 3:
    def label(k):
        return "big" if k > n else "small"

while total > 100:
    def never(k):
        return k
    total -= 1

if __name__ == "__main__":
    def greet(name):
        return "hello " + name

    print(greet("py"), label(10), label(1))
