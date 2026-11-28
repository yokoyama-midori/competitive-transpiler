# 期待する失敗: 変換エラー
# list と set の == と !=。dict の keys() と items() は、内部では list として扱っているので、set との比較（Python では True になる）と
# 区別できず、変換エラーにしている。区別できるようになれば、この test が通る（CPython の test_dict、test_unicode 由来）
print([1] == {1}, {1} == [1], {1, 2} != [1, 2], [] == set())
print({1: 1}.keys() == {1}, {1: 1}.items() == {(1, 1)}, {1: 1}.keys() != {2}, {1: 1, 2: 2}.keys() == {2, 1})
