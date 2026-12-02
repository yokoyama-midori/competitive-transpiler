import random

def get(value, present):
    print('argument', value, present)
    if present:
        return value
    return None

for left, right in [(True, True), (False, True), (True, False), (False, False)]:
    try:
        print(random.randint(get(4, left), get(4, right)))
    except TypeError as e:
        print(type(e).__name__, str(e))
