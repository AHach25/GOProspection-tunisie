"""Lanceur Python fiable pour Advans GO : démarre le serveur et ouvre le navigateur."""

import socket
import threading
import time
import webbrowser

import uvicorn

HOST = "127.0.0.1"
PORT = 8000
URL = f"http://{HOST}:{PORT}"


def is_port_open(host: str, port: int) -> bool:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.settimeout(0.5)
        return sock.connect_ex((host, port)) == 0


def open_browser_when_ready() -> None:
    for _ in range(40):
        if is_port_open(HOST, PORT):
            webbrowser.open(URL)
            return
        time.sleep(0.25)


def main() -> None:
    print("========================================================")
    print("   Advans GO - Prospection Commerciale Tunisie")
    print("========================================================")
    print()

    if is_port_open(HOST, PORT):
        print(f"Le serveur tourne deja sur {URL}.")
        print("Ouverture de votre navigateur...")
        webbrowser.open(URL)
        return

    print(f"Demarrage du serveur sur {URL}...")
    print("Votre navigateur va s'ouvrir automatiquement.")
    print("IMPORTANT : Laissez cette fenetre ouverte pendant l'utilisation.")
    print("========================================================")
    print()

    threading.Thread(target=open_browser_when_ready, daemon=True).start()
    uvicorn.run("app:app", host=HOST, port=PORT, log_level="info")


if __name__ == "__main__":
    main()
