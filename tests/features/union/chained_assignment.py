def initial():
    print('once')
    return 0


for i in range(2):
    left = right = initial()
    if i:
        left = 'text'
    right += 1
    print(left, right)

for i in range(2):
    score = count = 0
    score += 0.25
    count += 1
    print(score, count)
