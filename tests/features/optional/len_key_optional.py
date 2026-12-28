# len used as a callback over elements that are statically optional containers.
from collections import deque

balls = [None] * 3
balls[0] = deque([1, 2])
balls[1] = deque([1])
balls[2] = deque([1, 2, 3])

chosen = [balls[0], balls[1], balls[2]]
chosen.sort(key=len)
print([len(x) for x in chosen])

ordered = sorted(chosen, key=len, reverse=True)
print([len(x) for x in ordered])
print(list(map(len, chosen)))
print(min(chosen, key=len)[0], max(chosen, key=len)[0])
