# list[None] を要素にもつ list の要素へ、文字の list を代入する
H = 3
S = [[None] for _ in range(H)]
for i in range(H):
    S[i] = list("ab")
print(S, S[1][0] == "a")
