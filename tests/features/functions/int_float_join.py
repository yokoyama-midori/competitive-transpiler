# 変換時の警告: に int と float が混在しています
# 同じ関数を int と float で呼ぶと、引数の型は float に統一される（int の呼び出しの表示が Python と変わる場合がある）
def half(x):
    return x / 2


print(half(4), half(5.5))
