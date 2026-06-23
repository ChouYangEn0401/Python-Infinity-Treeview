"""讓使用者安裝後可以：
    infinity-treeview -V
    infinity-treeview --version
"""
from ._version import __version__


def main():
    import argparse

    parser = argparse.ArgumentParser(description="infinity-treeview CLI")
    parser.add_argument("-V", "--version", action="store_true", help="Show version")
    args = parser.parse_args()

    if args.version:
        print(__version__)
        return

    print(f"infinity-treeview v{__version__}")
