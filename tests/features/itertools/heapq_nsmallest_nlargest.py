# heapq.nsmallest と nlargest（key= 付きを含む。sorted(...)[:n] と同じ結果。yukicoder no5022 など）
import heapq

a = [5, 1, 4, 2, 3, 2]
print(heapq.nsmallest(3, a), heapq.nlargest(3, a), heapq.nsmallest(2, a, key=lambda v: -v), heapq.nlargest(2, a, key=lambda v: v % 3))
print(heapq.nsmallest(10, a), heapq.nlargest(0, a), heapq.nsmallest(2, "hello"), heapq.nlargest(2, [(1, "a"), (2, "b"), (2, "a")]))
print(heapq.nsmallest(2, {3: "x", 1: "y", 2: "z"}), heapq.nlargest(1, (4, 9, 2)))
