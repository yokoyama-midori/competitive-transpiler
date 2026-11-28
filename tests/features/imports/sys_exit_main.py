# sys.exit(main())（main は値を返さないので、終了コードは 0）
import sys


def main():
    print("run")


if __name__ == "__main__":
    sys.exit(main())
