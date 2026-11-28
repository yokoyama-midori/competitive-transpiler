# time モジュール（値は毎回変わるので、決まっている性質だけを確かめる）
import time

start = time.time()
t0 = time.perf_counter()
total = 0
for i in range(1000):
    total += i
time.sleep(0.01)
elapsed = time.time() - start
print(total, elapsed >= 0.0, elapsed < 5.0, start > 1.0e9)
print(time.perf_counter() - t0 >= 0.0, time.monotonic() >= 0.0, time.process_time() >= 0.0)
print(time.time_ns() > 10**18, time.time() > 0)
