import socket
import typing
from json import JSONDecodeError
from sys import argv, exit
from threading import Thread

import lastletter_mechanics
import shared


class Address:
    def __init__(self, ip: str, port: int):
        self.ip = ip
        self.port = port


class Client:
    def __init__(self, d: tuple[socket.socket, typing.Any], parent):
        self.server = parent

        self.sock = d[0]
        self.id = f"{d[1][0]}:{d[1][1]}"

        self.username = "Anonymous"
        self.prefix = f"[{self.id}]:"
        self.admin = False

        print(f"client {self.id} connected")

    def log(self, d: str):
        print(f"{self.prefix} {d}")

    def update_prefix(self):
        self.prefix = f"[{self.username}|{self.id}]:"

        if self.admin:
            self.prefix = f"(Admin) - {self.prefix}"

    def start_game(self):
        if not self.admin:
            self.send_error("not enough permissions")

            return

        players = self.server.get_clients(self)

        if len(players) < 1:
            self.send_error("not enough players to start the game")

            return

        self.server.start_game()

    def play_word(self, word: str):
        if not self.server.start:
            return

        if self.server.beginning:
            valid = False

            for prefix in self.server.start_prefix:
                if word.startswith(prefix):
                    valid = True

                    break

            if not valid:
                self.lose_hp()
                self.send_error(f"{word} does not begin with the start prefix")

                return
        else:
            if not word.startswith(self.server.current_prefix):
                self.lose_hp()

                self.send_error(
                    f"{word} does not begin with {self.server.current_prefix}"
                )

        feedback = self.server.handler.use_word(word)

        if not feedback:
            self.lose_hp()
            self.send_error(f"{word} is not a valid word")

            return

        self.server.new_word(word)

        if self.server.beginning:
            self.server.beginning = False

    def handle(self):
        self.log("handling client")

        try:
            while True:
                d = shared.customRecv(self.sock)

                if not d:
                    break

                # 0-9 conn
                # 10-19 in-game
                # 20-29 admin

                match d["op"]:
                    case 0:
                        self.auth(d["d"])
                    case 10:
                        self.play_word(d["d"])
                    case 11:
                        self.update_typing(d["d"])
                    case 20:
                        self.start_game()
                    case 21:
                        pass  # stop game
                    case 22:
                        pass  # add bot
                    case 23:
                        pass  # kick player
                    case _:
                        self.send_error(f"unknown op {d['op']}")
        except JSONDecodeError:
            self.log("invalid JSON payload")
        except (ConnectionResetError, ConnectionAbortedError, OSError):
            self.log("unexpected network disconnection")
        except Exception as e:
            self.log(f"error (disconnected): {e}")

        self.log("connection loop end")
        self.broadcast({"op": 11, "d": {"username": self.username}})
        self.server.clients.remove(self)

    def update_typing(self, d: dict):
        self.broadcast({"op": 1, "d": d})

    def auth(self, d: dict):
        self.log("authorizing")

        if not "username" in d:
            self.send_error("invalid username (no username), auth failed")

            return

        if 3 > len(d["username"]) > 15:
            self.send_error("invalid username (too short or too long), auth failed")

            return

        self.username = d["username"]

        if d["admin_password"] == self.server.admin_password:
            self.admin = True

        self.update_prefix()

        self.broadcast(
            {
                "op": 10,
                "d": {
                    "username": self.username,
                    "admin": self.admin,
                    "id": self.id,
                    "hp": self.server.default_hp,
                },
            }
        )

        self.log("authorized")
        self.log("sending clients")

        clients = self.server.get_clients(self)

        shared.customSend(
            self.sock,
            {
                "op": 0,
                "d": {
                    "clients": clients,
                    "admin": self.admin,
                    "id": self.id,
                    "hp": self.server.default_hp,
                },
            },
        )

    def lose_hp(self, amount=1):
        self.server.lose_hp(self.id, amount)

    def send_error(self, msg: str):
        shared.customSend(self.sock, {"op": 30, "d": msg})
        self.log(f"error: {msg}")

    def broadcast(self, d: dict):
        self.server.broadcast(d, self)


class Server:
    def __init__(self, address: Address):
        self.ip = address.ip
        self.port = address.port

        self.sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self.handler = lastletter_mechanics.LastLetterHandler()
        self.clients: list[Client] = []
        self.players = []
        self.current_player = 0
        self.default_hp = 3
        self.start_prefix = []
        self.current_prefix = ""
        self.start = False
        self.beginning = False

        self.admin_password = "123"

        self.sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        self.sock.bind((self.ip, self.port))
        self.sock.listen(4)

    def start_game(self):
        self.beginning = True
        self.current_player = 0
        self.players = self.get_all_clients()

        for i in range(len(self.players)):
            self.players[i]["hp"] = self.default_hp

        self.handler.init()
        self.start_prefix = self.handler.get_init_prefix()

        self.server_broadcast(
            {
                "op": 0,
                "d": {
                    "username": self.players[self.current_player]["username"],
                    "id": self.players[self.current_player]["id"],
                    "prefix": self.start_prefix,
                },
            }
        )

        self.start = True

    def lose_hp(self, amount: int, id: str):
        i = self.get_index_from_id(id)

        if not i:
            return

        self.players[i]["hp"] -= amount
        self.server_broadcast({"op": 2, "d": self.players[i]})

        if self.players[i]["hp"] < 0:
            self.players[i]["hp"] = 0
            self.kill_player(i)

    def kill_player(self, i: int):
        self.server_broadcast({"op": 3, "d": self.players[i]})
        self.players.pop(i)
        self.next_player()

    def next_player(self):
        self.current_player += 1

        if self.current_player > len(self.players) - 1:
            self.current_player = 0

    def new_word(self, word: str):
        self.current_prefix = self.handler.create_prefix(word)
        self.next_player()

        self.server_broadcast(
            {
                "op": 1,
                "d": {
                    "username": self.players[self.current_player]["username"],
                    "id": self.players[self.current_player]["id"],
                    "prefix": self.current_prefix,
                },
            }
        )

    def listen(self):
        self.log(
            f"socket server running on {self.ip}:{self.port}. admin password: {self.admin_password}"
        )

        try:
            while True:
                self.clients.append(Client(self.sock.accept(), self))

                Thread(target=self.clients[-1].handle, daemon=True).start()
        except KeyboardInterrupt:
            self.sock.close()

    def log(self, d: str):
        print(f"[Server] {d}")

    def broadcast(self, d: dict, client: Client):
        self.log(f"{client.prefix} is broadcasting")

        for c in self.clients:
            if c.id == client.id:
                continue

            shared.customSend(
                c.sock, {"op": 99, "d": {"username": client.username, "d": d}}
            )

            self.log(f"{client.prefix} broadcasted to {c.prefix} {d}")

    def server_broadcast(self, d: dict):
        self.log("server broadcast")

        for c in self.clients:
            shared.customSend(c.sock, {"op": 100, "d": d})
            self.log(f"server broadcasted to {c.prefix} {d}")

    def get_clients(self, me: Client):
        data = []

        for client in self.clients:
            if client.id == me.id:
                continue

            data.append(
                {"username": client.username, "admin": client.admin, "id": client.id}
            )

        return data

    def get_all_clients(self):
        data = []

        for client in self.clients:
            data.append(
                {"username": client.username, "admin": client.admin, "id": client.id}
            )

        return data

    def get_client_from_id(self, id: str):
        for client in self.clients:
            if client.id == id:
                return client

    def get_index_from_id(self, id: str):
        for index, client in enumerate(self.players):
            if client[id] == id:
                return index


if __name__ == "__main__":
    if len(argv) < 3:
        print(f"usage: {argv[0]} [IP] [PORT]")

        ip = "0.0.0.0"
        port = 25565
    else:
        ip = argv[1]
        port = int(argv[2])

    server = Server(Address(ip, port))
    server.listen()
