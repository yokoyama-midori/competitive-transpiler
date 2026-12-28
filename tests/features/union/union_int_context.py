# Using a union-typed expression where an integer is required selects the
# int arm at runtime.
n = int(input())
i = n if n > 0 else 1.5
a = [10, 20, 30, 40]
print(a[i - 1])
for j in range(i + 1):
    print(j, end=" ")
print()
k = 2.5 if n > 100 else 3
print(list(enumerate("ab", k + 1)))
