# dict.get の結果を None と比べて、無ければ作って登録する形（値の型は、分岐の中の代入で決まる）


def count(keys):
    groups = {}
    for k in keys:
        arr = groups.get(k)
        if arr is None:
            arr = [0] * 3
            groups[k] = arr
        arr[0] += 1
    for k, v in groups.items():
        print(k, v)


count([1, 2, 1, 3, 1])
