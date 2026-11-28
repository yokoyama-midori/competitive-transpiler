# 期待する失敗: 出力の差
# 引数に int と float の両方を渡す関数（変換器は、引数を float にそろえるため、int の呼び出しの表示が 12.0 になる）
def area(w, h, scale=1.0):
    return w * h * scale


print(area(2, 3), area(h=4, w=5), area(2, 3, scale=0.5))
print(area(w=2, h=3, scale=2))
