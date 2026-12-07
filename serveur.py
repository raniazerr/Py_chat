import socket
import sqlite3
import threading
from datetime import datetime

HOTE = "127.0.0.1"
PORT = 6000
BASE = "chat.db"

INVITE_PSEUDO = "Choisissez un pseudo >"
MENU = "1 : écrire un message   2 : voir la conversation   3 : qui est là >"

# La conversation est partagée par tous les threads : le verrou évite
# que deux threads la modifient en même temps.
conversation = []
verrou = threading.Lock()
connectes = set()


def charger_conversation():
    """Crée la table si besoin et recharge la conversation enregistrée."""
    db = sqlite3.connect(BASE)
    db.execute("""CREATE TABLE IF NOT EXISTS conversation (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        ligne TEXT NOT NULL)""")
    db.commit()
    lignes = [ligne for (ligne,) in db.execute("SELECT ligne FROM conversation ORDER BY id")]
    db.close()
    return lignes


def ajouter(ligne):
    """Ajoute une ligne à la conversation, l'enregistre dans chat.db et l'affiche."""
    with verrou:
        conversation.append(ligne)
        # une connexion SQLite ne se partage pas entre threads : on en ouvre une à chaque ajout
        db = sqlite3.connect(BASE)
        db.execute("INSERT INTO conversation (ligne) VALUES (?)", (ligne,))
        db.commit()
        db.close()
    print(ligne)


def envoyer(conn, *lignes):
    """Envoie une ou plusieurs lignes au client, chacune terminée par \\n."""
    texte = "".join(ligne + "\n" for ligne in lignes)
    conn.sendall(texte.encode("utf-8"))


def lire(lignes):
    """Lit une ligne du client ; renvoie None si le client s'est déconnecté."""
    ligne = lignes.readline()
    if ligne == "":
        return None
    return ligne.rstrip("\r\n")


def demander_pseudo(conn, lignes):
    envoyer(conn, INVITE_PSEUDO)
    while True:
        reponse = lire(lignes)
        if reponse is None:
            return None
        pseudo = reponse.strip()
        # 1 à 20 caractères, sans espace
        if not (1 <= len(pseudo) <= 20) or any(c.isspace() for c in pseudo):
            envoyer(conn, "Pseudo invalide.", INVITE_PSEUDO)
            continue
        with verrou:
            if pseudo not in connectes:
                connectes.add(pseudo)
                return pseudo
        envoyer(conn, "Ce pseudo est déjà connecté.", INVITE_PSEUDO)


def envoyer_conversation(conn):
    with verrou:
        copie = list(conversation)
    if not copie:
        copie = ["(vide)"]
    envoyer(conn, "--- conversation ---", *copie, "--- fin ---", MENU)


def gerer_client(conn, adresse):
    pseudo = None
    try:
        with conn, conn.makefile("r", encoding="utf-8", errors="replace") as lignes:
            pseudo = demander_pseudo(conn, lignes)
            if pseudo is None:
                return
            ajouter(f"*** {pseudo} s'est connecté(e)")
            envoyer(conn, f"Bienvenue {pseudo} !", MENU)

            while True:
                choix = lire(lignes)
                if choix is None:
                    break
                choix = choix.strip()

                if choix == "1":
                    envoyer(conn, "Votre message >")
                    message = lire(lignes)
                    if message is None:
                        break
                    # retire les espaces et les > de fin : aucune ligne ne doit ressembler à une invite
                    message = message.strip().rstrip(" >")
                    if message:
                        heure = datetime.now().strftime("%H:%M")
                        ajouter(f"[{heure}] {pseudo} : {message}")
                        envoyer(conn, "Message envoyé.", MENU)
                    else:
                        envoyer(conn, "Message vide.", MENU)
                elif choix == "2":
                    envoyer_conversation(conn)
                elif choix == "3":
                    with verrou:
                        liste = sorted(connectes)
                    envoyer(conn, "--- connectés ---", *liste, "--- fin ---", MENU)
                else:
                    envoyer(conn, "Choix invalide.", MENU)
    except (ConnectionResetError, ConnectionAbortedError, BrokenPipeError):
        pass  # le client a coupé brutalement : on traite comme un départ
    finally:
        if pseudo is not None:
            with verrou:
                connectes.discard(pseudo)
            ajouter(f"*** {pseudo} s'est déconnecté(e)")


def main():
    conversation.extend(charger_conversation())
    print(f"{len(conversation)} ligne(s) rechargée(s) depuis {BASE}")
    serveur = socket.create_server((HOTE, PORT))
    serveur.settimeout(1)  # accept() rend la main chaque seconde 
    print(f"Serveur en écoute sur {HOTE}:{PORT}")
    try:
        while True:
            try:
                conn, adresse = serveur.accept()
            except TimeoutError:
                continue
            conn.settimeout(None)  # le socket du client attend sans limite
            threading.Thread(target=gerer_client, args=(conn, adresse), daemon=True).start()
    except KeyboardInterrupt:
        print("Serveur arrêté.")
    finally:
        serveur.close()


if __name__ == "__main__":
    main()