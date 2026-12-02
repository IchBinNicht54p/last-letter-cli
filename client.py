import curses
import os
import socket
from sys import argv, exit
from threading import Thread

import shared


class Connection:
    def __init__(self):
        self.terminal_size = os.get_terminal_size()
        self.width = self.terminal_size.columns
        self.height = self.terminal_size.lines
        self.clients = {}

        self.sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)

        self.args = {
            "-addr": "0.0.0.0:25565",
            "-admin_password": "?",
            "-username": "Random",
        }
        self.addr: list = []

    def parse_args(self):
        op_size = 0
        op = ""

        if len(argv) < 2:
            print(f"usage: {argv[0]} [ARGS]")

            print(
                "\nargs:\n\n-addr [connection-address]\n-username [username]\n-admin_password [password]"
            )

        for arg in argv[1:]:
            if op_size < 1:
                op = arg
                op_size = 1

                if not op in self.args:
                    exit(f"unknown arguement {arg}")

                continue

            self.args[op] = arg
            op_size -= 1

        self.addr = self.args["-addr"].split(":")

    def connect(self):
        self.sock.connect((self.addr[0], int(self.addr[1])))

        shared.customSend(
            self.sock,
            {
                "op": 0,
                "d": {
                    "username": self.args["-username"],
                    "admin_password": self.args["-admin_password"],
                },
            },
        )

    def init_connection(self):
        self.parse_args()
        self.connect()
        Thread(target=self.handle_connection, daemon=True).start()

    def handle_connection(self):
        while True:
            d = shared.customRecv(self.sock, log=False)

            match d["op"]:
                case 0:
                    self.clients["You"] = {"username": "You"}
                    self.add_clients(d)
                case 10:
                    self.add_clients(d)

    def add_clients(self, d: dict):
        for client in d["d"]:
            self.clients[client["username"]] = client

    def remove_client(self, d):
        self.clients.pop(d["username"])

    def main(self, stdscr: curses.window):
        curses.set_escdelay(25)
        curses.curs_set(0)
        stdscr.nodelay(True)

        while True:
            key = stdscr.getch()

            if key == 27:
                break

            stdscr.addstr(0, self.width // 2, "Last Letter CLI")

            for index, client in enumerate(self.clients):
                stdscr.addstr(0, index + 1, self.clients[client]["username"])

            stdscr.refresh()


if __name__ == "__main__":
    client = Connection()
    client.init_connection()
    curses.wrapper(client.main)
