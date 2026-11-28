# 期待する失敗: 出力の差
# ASCII 以外の文字（Unicode）の判定（変換器は、文字列を ASCII として扱う）
for t in ["٣", "é", "É", "あ", "ß", "Ⅷ"]:
    print(repr(t), t.isalpha(), t.isalnum(), t.isupper(), t.islower(), t.isdigit(), t.isdecimal(), t.isnumeric(), t.isascii(), len(t))
