# with open(...) の本体が pass だけでも、ファイルを開く（存在しなければ FileNotFoundError で終了する）
with open("x") as f:
    pass
