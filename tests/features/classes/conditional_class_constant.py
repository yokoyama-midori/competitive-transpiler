USE_FIRST = False

if USE_FIRST:
    class First:
        value = 10
else:
    class Second:
        value = 20

print(Second.value)

if True:
    class Always:
        value = 7
else:
    class Never:
        value = 8

print(Always.value)
