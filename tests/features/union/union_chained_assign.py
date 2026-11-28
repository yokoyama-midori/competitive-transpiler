# 期待する失敗: ビルド失敗
# ユニオン型の変数を含む、連続した代入（cnt = ans = 5）で、値を、ユニオン型に変換していない
cnt = ans = 0
if len("ab") > 1:
    ans = "Handicapped"
else:
    cnt = ans = 5
print(cnt, ans)
