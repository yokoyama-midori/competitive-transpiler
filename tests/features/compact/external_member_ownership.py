# 変換のオプション: --compact

import time


class Box:
    def __init__(self):
        self.tv_sec = 3
        self.tv_nsec = 7


box = Box()
print(box.tv_sec, box.tv_nsec)
time.sleep(0)
