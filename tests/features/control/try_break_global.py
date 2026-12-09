# A global assigned before a try is still visible after a break in its handler.
blood = ["A", "B", "AB", "O"]
cnt = [0] * 4

while True:
    try:
        k, b = input().split(",")
    except EOFError:
        break
    cnt[blood.index(b)] += 1

print(*cnt, sep="\n")
