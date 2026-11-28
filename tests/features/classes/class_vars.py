class Config:
    MOD = 10**9 + 7
    NAMES = ["a", "b"]
    scale = 2.5

    def __init__(self, x):
        self.x = x

    def mod_mul(self, y):
        return self.x * y % Config.MOD

    def scaled(self):
        return self.x * self.scale


c = Config(10**6)
print(Config.MOD, c.MOD, c.mod_mul(10**6), Config.NAMES, c.scaled(), Config.scale)
