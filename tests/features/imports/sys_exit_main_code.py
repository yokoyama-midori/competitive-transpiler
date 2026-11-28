# sys.exit(main())（main が返した値が、終了コードになる）
import sys


def main():
    print("run")
    return 3


if __name__ == "__main__":
    sys.exit(main())
