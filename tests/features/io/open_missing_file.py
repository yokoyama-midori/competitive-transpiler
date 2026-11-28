# 存在しないファイルを開くと、FileNotFoundError で終了する（終了コードと、エラーの最終行が CPython と同じ）
f = open("data.txt")
