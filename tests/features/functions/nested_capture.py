# 入れ子の関数が、外側の変数（引数、ローカル変数、list）を読む
def main():
    n = 5
    base = [10, 20, 30]
    scale = 3

    def scaled(i):
        return base[i % len(base)] * scale + n

    out = []
    for i in range(4):
        out.append(scaled(i))
    base.append(40)
    print(out, scaled(3))
    scale = 100
    print(scaled(0))


main()
