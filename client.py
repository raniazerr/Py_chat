import socket

HOTE = "127.0.0.1"
PORT = 6000


def main():
    try:
        client = socket.create_connection((HOTE, PORT))
    except ConnectionRefusedError:
        print(f"Connexion refusée : aucun serveur sur {HOTE}:{PORT}.")
        print("Lancez d'abord 'python serveur.py' dans un autre terminal.")
        return

    try:
        with client, client.makefile("r", encoding="utf-8", errors="replace") as lignes:
            for ligne in lignes:
                ligne = ligne.rstrip("\r\n")
                if ligne.endswith(" >"):
                    # une invite : le serveur attend une réponse
                    reponse = input(ligne + " ")
                    client.sendall((reponse + "\n").encode("utf-8"))
                else:
                    print(ligne)
            print("Le serveur a fermé la connexion.")
    except (EOFError, KeyboardInterrupt):
        print()  # Ctrl+D, Ctrl+Z ou Ctrl+C : on quitte proprement
    except (ConnectionResetError, ConnectionAbortedError, BrokenPipeError):
        print("Le serveur a fermé la connexion.")


if __name__ == "__main__":
    main()