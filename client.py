import curses
import os
import socket
from sys import argv, exit

import shared

op_size = 0
op = ""

data = {"-addr": "0.0.0.0:25565", "-admin_password": "?", "-username": "Random"}

if len(argv) < 2:
    print(f"usage: {argv[0]} [ARGS]")

    print(
        "\nargs:\n\n-addr [connection-address]\n-username [username]\n-admin_password [password]"
    )

for arg in argv[1:]:
    if op_size < 1:
        op = arg
        op_size = 1

        if not op in data:
            exit(f"unknown arguement {arg}")

        continue

    data[op] = arg
    op_size -= 1

sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
address = data["-addr"].split(":")

sock.connect((address[0], int(address[1])))

shared.customSend(
    sock,
    {
        "op": 0,
        "d": {"username": data["-username"], "admin_password": data["-admin_password"]},
    },
)


def main(stdscr: curses.window):
    terminal_size = os.get_terminal_size()
    width = terminal_size.columns
    height = terminal_size.lines

    curses.set_escdelay(25)
    curses.curs_set(0)
    stdscr.nodelay(True)

    clients = shared.customRecv(sock, log=True)

    while True:
        key = stdscr.getch()

        if key == 27:
            break

        stdscr.addstr(0, width // 2, "Last Letter CLI")

        for index, client in enumerate(clients["d"]["clients"]):
            stdscr.addstr(0, index + 1, client["username"])

        stdscr.refresh()


if __name__ == "__main__":
    curses.wrapper(main)
