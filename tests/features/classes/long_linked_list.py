class Node:
    def __init__(self, v):
        self.v = v
        self.next = None


head = None
for i in range(300000):
    n = Node(i)
    n.next = head
    head = n
count = 0
total = 0
cur = head
while cur is not None:
    count += 1
    total += cur.v
    cur = cur.next
print(count, total, head.v)
head = None
print("released")
