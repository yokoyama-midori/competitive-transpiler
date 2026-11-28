n = int(input())
total = 0
words = []
for _ in range(n):
    a, w = input().split()
    total += int(a)
    words.append(w)
print(total, len(words), words[0], words[-1])
