# copy.copy and copy.deepcopy on union values preserve the arms and copy containers.
import copy
import sys

flag = len(sys.argv) > 3

u = [1, 2] if flag else (3, 4)
c = copy.copy(u)
d = copy.deepcopy(u)
if isinstance(c, list):
    c.append(9)
print(u, c, d)

a = [1, 2] if flag else {"k": 3}
a_copy = copy.copy(a)
a_deep = copy.deepcopy(a)
if isinstance(a_copy, list):
    a_copy.append(9)
else:
    a_copy["z"] = 0
if isinstance(a_deep, list):
    a_deep.append(8)
else:
    a_deep["y"] = 0
print(a, a_copy, a_deep)

b = [{"x": 1}] if flag else {"k": [1]}
b_shallow = copy.copy(b)
b_deep = copy.deepcopy(b)
if isinstance(b_shallow, list):
    b_shallow[0]["y"] = 2
else:
    b_shallow["k"].append(2)
if isinstance(b_deep, list):
    b_deep[0]["y"] = 3
else:
    b_deep["k"].append(3)
print(b, b_shallow, b_deep)

nested = []
nested.append({"x": [1]} if flag else [1, 2])
sh = copy.copy(nested)
dp = copy.deepcopy(nested)
sh0 = sh[0]
if isinstance(sh0, dict):
    sh0["x"].append(2)
else:
    sh0.append(2)
dp0 = dp[0]
if isinstance(dp0, dict):
    dp0["x"].append(3)
else:
    dp0.append(3)
print(nested, sh, dp)
