# Non-integer arms used where an integer is required raise TypeError at
# runtime instead of being truncated.
n = int(input())
i = n if n > 0 else 1.5
a = [10, 20]
try:
    print(a[i - 1])
except TypeError as e:
    print("list:", e)
try:
    for j in range(i + 1):
        print(j)
except TypeError as e:
    print("range:", e)
