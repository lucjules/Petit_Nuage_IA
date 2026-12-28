"""Commandes simples : installer via le script, lancer et apprendre."""
from __future__ import annotations

import argparse
import json
import sys
import threading
import urllib.error
import urllib.request
import webbrowser
from pathlib import Path

from . import __version__
from .assistant import repondre
from .serveur import dossier_donnees_defaut, servir
from .stockage import Stockage


def _reference_chat(store, reference=None, creer=False):
    if reference:
        chat = store.trouver_par_nom_ou_id(reference)
        if chat is None:
            raise ValueError(f"Chat introuvable : {reference}. Utilise l'identifiant affiché par 'chats'.")
        return chat
    chats = store.chats()
    if chats:
        return chats[0]
    if creer:
        return store.nouveau_chat()
    raise ValueError("Aucun chat. Crée-en un avec : python petit-nuage nouveau")


def _http(port, chemin, methode="GET", payload=None, csrf=None):
    headers = {}
    data = None
    if payload is not None:
        data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        headers.update({"Content-Type": "application/json", "X-PN-CSRF": csrf or ""})
    requete = urllib.request.Request(f"http://127.0.0.1:{port}{chemin}", data=data,
                                     headers=headers, method=methode)
    try:
        with urllib.request.urlopen(requete, timeout=3) as reponse:
            return json.loads(reponse.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        try:
            message = json.loads(exc.read().decode("utf-8")).get("erreur", str(exc))
        except Exception:
            message = str(exc)
        raise ValueError(f"Serveur local : {message}") from exc


def _serveur_actif(port):
    try:
        statut = _http(port, "/api/status")
        return statut.get("version", "").startswith("4.")
    except (urllib.error.URLError, TimeoutError, ConnectionError, OSError, ValueError):
        return False


def _apprendre(args):
    # Si l'interface tourne, passer par son API évite deux écrivains JSON concurrents
    # et rend l'exemple immédiatement visible dans le navigateur.
    if _serveur_actif(args.port):
        config = _http(args.port, "/api/config")
        csrf = config["csrf"]
        chats = _http(args.port, "/api/chats")["chats"]
        chat = next((c for c in chats if args.chat and (c["id"] == args.chat or c["name"].casefold() == args.chat.casefold())), None)
        if chat is None and args.chat:
            raise ValueError(f"Chat introuvable sur le serveur : {args.chat}")
        if chat is None:
            chat = chats[0] if chats else _http(args.port, "/api/chats/new", "POST", {"name": "Nouveau chat"}, csrf)["chat"]
        resultat = _http(args.port, "/api/teach", "POST", {
            "chat_id": chat["id"], "question": args.question, "reponse": args.reponse,
        }, csrf)
        exemple, cree = resultat["exemple"], resultat["cree"]
    else:
        store = Stockage(args.data_dir)
        chat = _reference_chat(store, args.chat, creer=True)
        exemple, cree = store.apprendre(chat["id"], args.question, args.reponse)
    action = "Appris" if cree else "Réponse mise à jour"
    print(f"{action} dans « {chat['name']} » : {exemple['question']} → {exemple['reponse']}")
    print("Le mode appris s'abstiendra si une future question est trop différente.")
    return 0


def _lancer(args):
    serveur = servir(args.port, args.data_dir)
    url = f"http://127.0.0.1:{serveur.server_port}"
    if not args.no_browser:
        threading.Timer(0.4, lambda: webbrowser.open(url)).start()
    try:
        serveur.serve_forever()
    except KeyboardInterrupt:
        print("\nArrêt de Petit Nuage.")
    finally:
        serveur.server_close()
    return 0


def _chat(args):
    store = Stockage(args.data_dir)
    chat = _reference_chat(store, args.chat, creer=True)
    print(f"Chat « {chat['name']} ». Commandes : /apprendre, /exemples, /quitter")
    print("Arrête l'interface web avant d'utiliser ce terminal sur les mêmes données.")
    for message in chat["messages"]:
        print(f"{'Toi' if message['role'] == 'user' else 'Nuage'} : {message['texte']}")
    while True:
        try:
            texte = input("Toi > ").strip()
        except (EOFError, KeyboardInterrupt):
            print()
            break
        if not texte:
            continue
        if texte in ("/quitter", "/quit", "/exit"):
            break
        if texte == "/exemples":
            for ex in store.chat(chat["id"])["examples"]:
                print(f"- {ex['question']} → {ex['reponse']}")
            continue
        if texte == "/apprendre":
            try:
                question = input("Question à apprendre > ")
                reponse = input("Réponse exacte > ")
                store.apprendre(chat["id"], question, reponse)
                print("Enregistré localement.")
            except (ValueError, EOFError) as exc:
                print(f"Refusé : {exc}")
            continue
        try:
            resultat = repondre(store, chat["id"], texte, args.seuil)
            print(f"Nuage > {resultat['reponse']}\n[{resultat['origine']}]")
        except ValueError as exc:
            print(f"Erreur : {exc}")
    return 0


def _chats(args):
    chats = Stockage(args.data_dir).chats()
    if not chats:
        print("Aucun chat.")
    for chat in chats:
        print(f"{chat['id']}  {chat['name']}  ({len(chat['examples'])} exemples, {len(chat['messages'])} messages)")
    return 0


def _nouveau(args):
    chat = Stockage(args.data_dir).nouveau_chat(args.nom)
    print(f"Chat créé : {chat['id']} — {chat['name']}")
    return 0


def _renommer(args):
    store = Stockage(args.data_dir)
    chat = _reference_chat(store, args.chat)
    store.renommer(chat["id"], args.nom)
    print("Chat renommé.")
    return 0


def _supprimer(args):
    store = Stockage(args.data_dir)
    chat = _reference_chat(store, args.chat)
    confirmation = input(f"Supprimer définitivement « {chat['name']} » et ses exemples ? Tape OUI : ")
    if confirmation != "OUI":
        print("Annulé.")
        return 1
    store.supprimer_chat(chat["id"])
    print("Chat supprimé. La copie .bak précédente peut encore contenir les données.")
    return 0


def _exemples(args):
    store = Stockage(args.data_dir)
    chat = _reference_chat(store, args.chat)
    if args.oublier:
        confirmation = input(f"Effacer les {len(chat['examples'])} exemples de « {chat['name']} » ? Tape OUI : ")
        if confirmation != "OUI":
            print("Annulé.")
            return 1
        store.vider_exemples(chat["id"])
        print("Exemples effacés.")
    else:
        for ex in chat["examples"]:
            print(f"{ex['id']}  {ex['question']} → {ex['reponse']}")
    return 0


def _exporter(args):
    store = Stockage(args.data_dir)
    destination = Path(args.fichier).expanduser()
    if destination.exists():
        raise ValueError("Le fichier existe déjà ; choisis un autre nom pour ne rien écraser.")
    destination.write_text(json.dumps(store.data, ensure_ascii=False, indent=2, allow_nan=False)+"\n", encoding="utf-8")
    try:
        destination.chmod(0o600)
    except OSError:
        pass
    print(f"Export écrit : {destination} (données non chiffrées).")
    return 0


def _importer(args):
    source = Path(args.fichier).expanduser()
    brut = json.loads(source.read_text(encoding="utf-8"))
    Stockage.valider(brut)
    confirmation = input("REMPLACER toutes les données locales actuelles par cet import ? Tape OUI : ")
    if confirmation != "OUI":
        print("Annulé.")
        return 1
    store = Stockage(args.data_dir)
    store.importer(brut)
    print("Import terminé. Une copie .bak des données précédentes a été conservée.")
    return 0


def parser():
    p = argparse.ArgumentParser(prog="petit-nuage", description="Assistant local qui retrouve tes propres réponses et sait s'abstenir.")
    p.add_argument("--version", action="version", version=__version__)
    p.add_argument("--data-dir", type=Path, default=dossier_donnees_defaut(), help="Dossier des données locales")
    sub = p.add_subparsers(dest="commande", required=True)
    s = sub.add_parser("lancer", help="Lance l'interface sur 127.0.0.1")
    s.add_argument("--port", type=int, default=8765)
    s.add_argument("--no-browser", action="store_true")
    s.set_defaults(func=_lancer)
    s = sub.add_parser("apprendre", help="Apprends une question et sa réponse")
    s.add_argument("question")
    s.add_argument("reponse")
    s.add_argument("--chat")
    s.add_argument("--port", type=int, default=8765)
    s.set_defaults(func=_apprendre)
    s = sub.add_parser("chat", help="Discute dans le terminal, serveur web arrêté")
    s.add_argument("chat", nargs="?")
    s.add_argument("--seuil", type=float, default=.54)
    s.set_defaults(func=_chat)
    s = sub.add_parser("chats", help="Liste les chats")
    s.set_defaults(func=_chats)
    s = sub.add_parser("nouveau", help="Crée un chat")
    s.add_argument("nom", nargs="?", default="Nouveau chat")
    s.set_defaults(func=_nouveau)
    s = sub.add_parser("renommer", help="Renomme un chat")
    s.add_argument("chat")
    s.add_argument("nom")
    s.set_defaults(func=_renommer)
    s = sub.add_parser("supprimer", help="Supprime un chat après confirmation")
    s.add_argument("chat")
    s.set_defaults(func=_supprimer)
    s = sub.add_parser("exemples", help="Liste ou efface les exemples")
    s.add_argument("chat", nargs="?")
    s.add_argument("--oublier", action="store_true")
    s.set_defaults(func=_exemples)
    s = sub.add_parser("exporter", help="Exporte toutes les données JSON")
    s.add_argument("fichier")
    s.set_defaults(func=_exporter)
    s = sub.add_parser("importer", help="Remplace les données après validation et confirmation")
    s.add_argument("fichier")
    s.set_defaults(func=_importer)
    return p


def main(argv=None):
    args = parser().parse_args(argv)
    try:
        return args.func(args)
    except (ValueError, OSError, json.JSONDecodeError) as exc:
        print(f"Erreur : {exc}", file=sys.stderr)
        return 2
