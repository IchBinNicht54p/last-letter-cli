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
        players = self.server.get_clients(self)

        if len(players) < 1:
            self.send_error("not enough players to start the game")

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
                        pass  # play word
                    case 11:
                        pass  # update typing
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
            {"op": 10, "d": {"username": self.username, "admin": self.admin}}
        )

        self.log("authorized")
        self.log("sending clients")

        clients = self.server.get_clients(self)

        shared.customSend(self.sock, {"op": 0, "d": {"clients": clients}})

    def send_error(self, msg: str):
        shared.customSend(self.sock, {"op": 30, "d": "invalid username"})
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

        self.admin_password = "123"

        self.sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        self.sock.bind((self.ip, self.port))
        self.sock.listen(4)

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

    def get_clients(self, me: Client):
        data = []

        for client in self.clients:
            if client.id == me.id:
                continue

            data.append({"username": client.username, "admin": client.admin})

        return data


if __name__ == "__main__":
    if len(argv) < 3:
        exit(f"usage: {argv[0]} [IP] [PORT]")

    server = Server(Address(argv[1], int(argv[2])))
    server.listen()
