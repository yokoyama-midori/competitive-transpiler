# isinstance の第 2 引数に、typing の List、Tuple、Dict、Set を使える（list、tuple、dict、set と同じ）
import typing
from typing import Dict, List, Set, Tuple

a = [1, 2]
b = (3, 4)
c = 5
if isinstance(a, List) or isinstance(a, Tuple):
    print(*a)
else:
    print(a)
if isinstance(b, List) or isinstance(b, Tuple):
    print(*b)
else:
    print(b)
print(isinstance(c, List), isinstance(c, Tuple))
print(isinstance({1: 2}, Dict), isinstance({1}, Set), isinstance(a, typing.Dict))
print(isinstance(a, (Dict, List)))
