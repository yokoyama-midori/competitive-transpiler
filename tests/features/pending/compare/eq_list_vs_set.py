# 期待する失敗: 変換エラー
# A list never equals a set with the same elements, in either operand
# order, while dict views compare as sets (order does not matter).
# The transpiler represents dict keys()/items() like lists internally, so
# it cannot distinguish a list/set comparison from a view/set comparison
# and rejects both with a conversion error; when that is fixed, this passes.
d = {7: 49, 8: 64}
print([7, 8] == {7, 8}, {7, 8} != [7, 8], [] == set())
print(d.keys() == {8, 7}, d.items() == {(7, 49), (8, 64)}, d.keys() != {7}, d.items() != {(8, 64)})
