# 期待する失敗: 変換エラー
class Box:
    def __init__(self):
        self.items = []

    def get(self):
        return self.items


box = Box()
box.get().append("s")
print(box.items)
