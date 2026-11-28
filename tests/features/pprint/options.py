from pprint import pformat, pprint

data = {"alpha": [list(range(25))], "beta": [[1, 2, 3], [4]], "eps": [[1, 2, 3]]}
nest = {"a": {"b": {"c": [1, 2, 3]}}, "d": {"e": {"f": [4]}}}
print(pformat(data, width=40))
print(pformat(data, width=20, indent=4))
print(pformat(data, indent=3))
print(pformat(list(range(40)), compact=True))
print(pformat(list(range(40)), width=30, compact=True))
print(pformat(data, depth=1))
print(pformat(data, depth=2))
print(pformat(nest, depth=1), pformat(nest, depth=2), pformat(nest, depth=3))
print(pformat([[[[1]]]], depth=2))
print(pformat((1, (2, (3, (4,)))), depth=2))
print(pformat({"b": 1, "a": 2}, sort_dicts=False))
print(pformat({"b": [1] * 30, "a": [2]}, sort_dicts=False, width=30))
pprint(data, width=30)
pprint(data, indent=2, width=50)
pprint(list(range(30)), None, 1, 40)
print(pformat(data, 2, 30, 2))
for bad in range(3):
    try:
        if bad == 0:
            pformat(data, indent=-1)
        elif bad == 1:
            pformat(data, depth=0)
        else:
            pformat(data, width=0)
    except ValueError as e:
        print(e)
