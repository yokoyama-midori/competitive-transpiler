# Nested replacement fields in f-string format specs (width/precision given by variables)
V, N = 5, 8
print(f"{V:0{N}b}", f"{V:{N}}|", f"{V:<{N}}|", f"{V:>{N}d}|", f"{V:^{N}}|", f"{3.14159:{N}.{3}f}|", f"{'ab':*^{N}}|", f"{V:0{N + 2}b}"[::-1])
w, p = 10, 2
print(f"{2 / 3:{w}.{p}f}|", f"{1234567:,}|", f"{V:#0{N}x}", f"{'x':{w}}|")
for n in range(1, 4):
    print(f"{n:0{n + 1}d}", f"{n:{'>'}{4}}")
