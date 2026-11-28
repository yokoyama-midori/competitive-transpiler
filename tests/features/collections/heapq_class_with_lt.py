# 期待する失敗: 出力の差
# __lt__ を定義したクラスのオブジェクトを heapq に入れる（変換器は、__lt__ を使わず、入れた順に取り出す）
import heapq


class Item:
    def __init__(self, key, name):
        self.key = key
        self.name = name

    def __lt__(self, other):
        return self.key < other.key


heap = []
for key, name in [(5, "e"), (1, "a"), (3, "c"), (4, "d"), (2, "b")]:
    heapq.heappush(heap, Item(key, name))
while heap:
    item = heapq.heappop(heap)
    print(item.key, item.name)
