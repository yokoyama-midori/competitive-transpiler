# With base 0, int() infers the base from a 0x/0o/0b prefix after an
# optional sign. A single underscore may separate digits or follow the
# prefix directly; leading, trailing, or doubled underscores are errors.
# The same underscore rules apply with an explicit base.
valid = ['-0xDE_AD', '+0o1_2_3', '+0b1010_0110', '0X_F00D', '-9_876_543', '-0o_17_7']
for s in valid:
    print(int(s, 0))
print(int('F00_D', 16), int('1_0_1', 2), int('-1_2', 8), int('z_z', 36))
print(int('-0xBE_EF', 16), int('+0b110_1010', 2), int('-0o_5_1', 8))
for s in ['0b_', '1___0', '_99', '99_', '0x__AB', '+_7']:
    try:
        print(int(s, 0))
    except ValueError:
        print("ValueError", s)
