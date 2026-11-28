a = {1, 2, 3, 4}
a.difference_update({2, 9})
print(sorted(a))
a.intersection_update({1, 3, 5})
print(sorted(a))
a.symmetric_difference_update({3, 7})
print(sorted(a))
print({1, 2}.isdisjoint({3}), {1, 2}.isdisjoint({2, 5}), set().isdisjoint({1}))
b = {1, 2, 3}
print(sorted(b.union({5}, {6, 7})), sorted(b.intersection({1, 2, 3, 4}, {2, 3})), sorted(b.difference({1}, {2})))
c = {1}
c.update([2, 3], {4})
print(sorted(c))
