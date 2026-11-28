# dict の添字が Optional（None かもしれない値）のとき: None でなければ、その値で引き、None なら KeyError
dic = {0: ["a", "b"], 1: ["c"]}
lst = [0, None, 1]
for j in range(3):
    if lst[j] != None and "a" in dic[lst[j]]:
        dic[lst[j]].remove("a")
print(dic)
cnt = {1: 10}
k = [1, None][0]
cnt[k] += 5
print(cnt[k], cnt)
try:
    k2 = [1, None][1]
    print(cnt[k2])
except KeyError as e:
    print("KeyError", e)
