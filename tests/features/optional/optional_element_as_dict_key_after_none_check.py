# 期待する失敗: ビルド失敗
# list[Optional[int]] の要素を、None でないと確かめたあとの式で、dict のキーに使う
dic = {0: ["a", "b"], 1: ["c"]}
lst = [0, None, 1]
for j in range(3):
    if lst[j] != None and "a" in dic[lst[j]]:
        dic[lst[j]].remove("a")
print(dic)
