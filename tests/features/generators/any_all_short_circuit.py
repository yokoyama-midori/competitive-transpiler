# any / all に渡すジェネレータ式は、結果が決まった時点で止まる（それ以降の要素の式は評価しない。CPython の test_builtin、MicroPython の assign_expr 由来）
def f(i):
    print("f", i)
    return i
print(any(f(i) > 2 for i in range(6)), all(f(i) < 2 for i in range(6)))
print(any(i * j == 6 for i in range(4) for j in range(4) if i != j), all(i % 2 == 0 for i in range(0, 8, 2)))
xs = [[1, 2], [3]]
print(any(len(r) > 1 for r in xs), all(r for r in xs), any(s == "b" for s in "abc"))
def foo():
    print("any", any((hit := i) % 5 == 3 and (hit % 2) == 0 for i in range(10)))
    return hit


hit = 123
print(foo())
print(hit)
print("all", all((last := i) < 3 for i in range(10)), last)
