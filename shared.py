import json
import socket


def customSend(sock: socket.socket, d: dict, log=True):
    if log:
        print(f"custom send: {d}")

    sock.send(json.dumps(d).encode())


def customRecv(sock: socket.socket, s=4096, log=True) -> dict:
    d = json.loads(sock.recv(s).decode())

    if log:
        print(f"custom recv: {d}")

    return d
