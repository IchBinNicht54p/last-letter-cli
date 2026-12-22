import curses
import os
import socket
import traceback
from sys import argv, exit, hexversion
from threading import Thread

import shared


class Connection:
    def __init__(self):
        self.terminal_size = os.get_terminal_size()
        self.width = self.terminal_size.columns
        self.height = self.terminal_size.lines
        self.clients = {}

        self.sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self.admin = False
        self.start = False
        self.my_turn = False
        self.id = ""
        self.current_prefix = ""
        self.current_player = ""

        self.args = {
            "-addr": "0.0.0.0:25565",
            "-admin_password": "?",
            "-username": "Random",
        }
        self.addr: list = []

        self.fps = 30
        self.game_title = "Last Letter CLI"
        self.admin_text = "Press ENTER to start, can only start with 2+ players"
        self.alert_message = ""
        self.alert_timer = 0
        self.default_alert_timer = 120
        self.input = ""
        self.opponent_input = ""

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

    def start_game(self):
        shared.customSend(self.sock, {"op": 20}, log=False)

    def init_connection(self):
        self.parse_args()
        self.connect()
        Thread(target=self.handle_connection, daemon=True).start()

    def alert(self, msg: str):
        self.alert_timer = self.default_alert_timer
        self.alert_message = msg

    def handle_connection(self):
        while True:
            d = shared.customRecv(self.sock, log=False)

            match d["op"]:
                case 0:
                    self.admin = d["d"]["admin"]
                    self.id = d["d"]["id"]

                    self.clients["You"] = {
                        "username": "You",
                        "hp": d["d"]["hp"],
                        "admin": self.admin,
                    }

                    for client in d["d"]["clients"]:
                        self.add_client(client)
                case 30:
                    self.alert(f"server sent error: {d['d']}")

                case 99:
                    payload = d["d"]["d"]["d"]

                    match d["d"]["d"]["op"]:
                        case 1:
                            self.opponent_input = payload
                        case 10:
                            self.add_client(payload)
                        case 11:
                            self.remove_client(payload)
                case 100:
                    payload = d["d"]["d"]

                    match d["d"]["op"]:
                        case 0:
                            self.start = True

                            self.current_player = payload["username"]
                            self.current_prefix = ""

                            for prefix in payload["prefix"]:
                                self.current_prefix += f"{prefix} "

                            if payload["id"] == self.id:
                                self.my_turn = True
                                self.input = ""
                            else:
                                self.my_turn = False
                                self.opponent_input = ""
                        case 1:
                            self.current_player = payload["username"]
                            self.current_prefix = payload["prefix"]

                            if payload["id"] == self.id:
                                self.my_turn = True
                                self.input = ""
                            else:
                                self.my_turn = False
                                self.opponent_input = ""
                        case 2:
                            self.clients[payload["id"]]["hp"] = payload["hp"]

                        case 3:
                            if payload["id"] == self.id:
                                self.alert(
                                    "you have just died! you are no longer in the game"
                                )
                            else:
                                self.alert(f"{payload['username']} has just died!")

    def add_client(self, d: dict):
        self.clients[d["username"]] = d

    def remove_client(self, d):
        self.clients.pop(d["username"])

    def handle_input(self, key: int):
        if key == 0:
            return

        if key in (curses.KEY_BACKSPACE, 127, ord("\b")):
            self.input = self.input[:-1]

            shared.customSend(self.sock, {"op": 11, "d": self.input}, log=False)

            return

        if key in (10, 13, curses.KEY_ENTER):
            return

        if 32 <= key <= 255:
            self.input += chr(key)

            shared.customSend(self.sock, {"op": 11, "d": self.input}, log=False)

    def draw_line(self, stdscr: curses.window, x, y, text):
        stdscr.move(y, x)
        stdscr.clrtoeol()
        stdscr.addstr(y, x, text)

    def main(self, stdscr: curses.window):
        curses.set_escdelay(25)
        curses.curs_set(0)
        stdscr.nodelay(True)

        while True:
            key = stdscr.getch()

            if key == 27:
                break

            if key in (10, 13, curses.KEY_ENTER):
                if not self.start and self.admin:
                    self.start_game()

                if self.start and self.my_turn:
                    shared.customSend(
                        self.sock, {"op": 10, "d": self.input.lower()}, log=False
                    )

            stdscr.addstr(0, (self.width // 2) - len(self.game_title), self.game_title)

            for index, client in enumerate(self.clients):
                if self.clients[client]["admin"]:
                    admin_text = "(Admin)"
                else:
                    admin_text = "(Player)"

                self.draw_line(
                    stdscr,
                    2,
                    index + 2,
                    f"{index}: ({"self.clients[client]['hp']"} HP) {self.clients[client]['username']} {admin_text}",
                )

            if self.admin and not self.start:
                stdscr.addstr(8, 2, self.admin_text)

            if self.alert_timer > 0:
                self.draw_line(
                    stdscr,
                    2,
                    self.height - 2,
                    f"{self.alert_timer} {self.alert_message}",
                )

                if self.alert_timer <= 1:
                    self.draw_line(stdscr, 2, self.height - 2, "")

                self.alert_timer -= 1

            if self.start:
                stdscr.addstr(12, 2, "Game in progress")

                self.draw_line(
                    stdscr,
                    2,
                    13,
                    f"{self.current_player}, create a word starting with {self.current_prefix}",
                )

                if self.my_turn:
                    self.draw_line(
                        stdscr,
                        2,
                        14,
                        "It's your turn. Start typing and words will appear. Press enter to finish your answer",
                    )

                    self.draw_line(stdscr, 2, 17, f"Your text: {self.input}")
                    self.handle_input(key)
                else:
                    self.draw_line(
                        stdscr,
                        2,
                        14,
                        f"{self.current_player} is currently typing. This text will change when it's your turn",
                    )

                    self.draw_line(stdscr, 2, 17, f"Their text: {self.opponent_input}")

            stdscr.noutrefresh()
            curses.doupdate()

            curses.napms(int(1000 / self.fps))


if __name__ == "__main__":
    client = Connection()
    client.init_connection()
    curses.wrapper(client.main)
