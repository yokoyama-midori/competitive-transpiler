# 値を返さない入れ子の関数と、キーワード引数、既定値
def report(items):
    lines = []

    def emit(label, value=0, suffix="!"):
        lines.append(f"{label}={value}{suffix}")

    for i, it in enumerate(items):
        emit(it, i)
    emit("end")
    emit(suffix="?", label="kw", value=99)
    return lines


print(report(["a", "b"]))
