# 期待する失敗: ビルド失敗
# ユニオン型の要素の list を、sort(key=lambda) で並べる（ラムダの中で、ユニオン型の arm の変数が、宣言されていない）
M = [[int(i) for i in "3 4".split()] + [chr(ord("A") + j)] for j in range(3)]
M.sort(key=lambda x: (x[0], -x[1]), reverse=True)
print("\n".join([i[-1] for i in M]))
