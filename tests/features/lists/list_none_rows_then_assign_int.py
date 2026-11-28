# 期待する失敗: ビルド失敗
# list([None] * n for ...) で作った、None の行を、あとから int で更新する（list[list[None]] から list[list[Optional[int]]] へ、変換していない）
N = 3
m = list([None] * N for _ in range(N))
m[1][2] = 5
print(m)
