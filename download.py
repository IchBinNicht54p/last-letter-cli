import os
from sys import argv, exit

from requests import get

if not os.path.exists("packs"):
    os.mkdir("packs")


def download_pack(url: str, name: str):
    words = get(url).text.split("\n")

    with open(f"packs/{name}.wordpack", "w") as f:
        f.writelines(f"{word}," for word in words)


if __name__ == "__main__":
    if len(argv) < 3:
        exit(f"usage: {argv[0]} [URL] [NAME]")

    print(f"downloading {argv[2]} ({argv[1]})")

    download_pack(argv[1], argv[2])
