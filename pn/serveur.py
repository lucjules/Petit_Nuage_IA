"""Serveur HTTP local uniquement, sans dépendance tierce."""
from __future__ import annotations

import ipaddress
import json
import secrets
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit

from . import __version__
from .assistant import repondre
from .stockage import Stockage

BASE = Path(__file__).resolve().parent.parent
UI = Path(__file__).resolve().parent / "ui"
MAX_CORPS = 2_000_000


def dossier_donnees_defaut():
    import os
    return Path(os.environ.get("PETIT_NUAGE_DATA_DIR", Path.home()/".local/share/petit-nuage"))


class ServeurPetitNuage(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = True

    def __init__(self, adresse, dossier):
        self.stockage = Stockage(dossier)
        self.csrf = secrets.token_urlsafe(32)
        self.verrou_debit = threading.Lock()
        self.debit = {}
        super().__init__(adresse, Gestionnaire)


class Gestionnaire(BaseHTTPRequestHandler):
    server_version = "PetitNuage/4"
    sys_version = ""

    def _autorise(self):
        try:
            if not ipaddress.ip_address(self.client_address[0]).is_loopback:
                return False
            hote = urlsplit("//"+self.headers.get("Host", "")).hostname
            if hote not in ("127.0.0.1", "localhost", "::1"):
                return False
            origine = self.headers.get("Origin")
            if origine:
                cible = urlsplit(origine)
                if cible.scheme != "http" or cible.netloc != self.headers.get("Host"):
                    return False
            return True
        except (ValueError, UnicodeError):
            return False

    def _debit_autorise(self):
        maintenant = time.monotonic()
        with self.server.verrou_debit:
            ip = self.client_address[0]
            anciens = [t for t in self.server.debit.get(ip, []) if maintenant-t < 60]
            if len(anciens) >= 90:
                self.server.debit[ip] = anciens
                return False
            anciens.append(maintenant)
            self.server.debit[ip] = anciens
            return True

    def _envoyer(self, code, corps, type_contenu, entetes=None):
        self.send_response(code)
        self.send_header("Content-Type", type_contenu)
        self.send_header("Content-Length", str(len(corps)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("X-Frame-Options", "DENY")
        self.send_header("Content-Security-Policy", "default-src 'self'; script-src 'self'; style-src 'self'; connect-src 'self'; img-src 'self' data:; base-uri 'none'; form-action 'self'; frame-ancestors 'none'")
        for cle, valeur in (entetes or {}).items():
            self.send_header(cle, valeur)
        self.end_headers()
        self.wfile.write(corps)

    def _json(self, code, objet, entetes=None):
        corps = json.dumps(objet, ensure_ascii=False, allow_nan=False).encode("utf-8")
        self._envoyer(code, corps, "application/json; charset=utf-8", entetes)

    def _erreur(self, code, message):
        self._json(code, {"erreur": message})

    def do_GET(self):
        if not self._autorise():
            self._erreur(403, "Accès local refusé.")
            return
        chemin = urlsplit(self.path).path
        try:
            if chemin == "/":
                self._envoyer(200, (UI/"index.html").read_bytes(), "text/html; charset=utf-8")
            elif chemin in ("/static/app.js", "/static/style.css"):
                type_contenu = "text/javascript; charset=utf-8" if chemin.endswith(".js") else "text/css; charset=utf-8"
                self._envoyer(200, (UI/chemin.rsplit("/", 1)[1]).read_bytes(), type_contenu)
            elif chemin == "/api/config":
                self._json(200, {"csrf": self.server.csrf})
            elif chemin == "/api/status":
                self._json(200, {"version": __version__, "mode": "réponses apprises locales",
                                  "generatif": False, "reseau": False, "competences": True})
            elif chemin == "/api/chats":
                self._json(200, {"chats": self.server.stockage.chats()})
            elif chemin == "/api/export":
                corps = json.dumps(self.server.stockage.data, ensure_ascii=False, indent=2, allow_nan=False).encode("utf-8")
                self._envoyer(200, corps, "application/json; charset=utf-8",
                              {"Content-Disposition": "attachment; filename=petit-nuage-v4.json"})
            else:
                self._erreur(404, "Route inconnue.")
        except (OSError, ValueError) as exc:
            self._erreur(400, str(exc)[:200])
        except (BrokenPipeError, ConnectionResetError):
            pass

    def do_POST(self):
        if not self._autorise():
            self._erreur(403, "Accès local refusé.")
            return
        if not self._debit_autorise():
            self._erreur(429, "Trop de requêtes ; patiente une minute.")
            return
        if not secrets.compare_digest(self.headers.get("X-PN-CSRF", ""), self.server.csrf):
            self._erreur(403, "Jeton CSRF absent ou invalide.")
            return
        if self.headers.get("Content-Type", "").split(";")[0].strip().lower() != "application/json":
            self._erreur(415, "Content-Type application/json requis.")
            return
        try:
            taille = int(self.headers.get("Content-Length", "0"))
            if taille <= 0 or taille > MAX_CORPS:
                self._erreur(413, "Corps de requête absent ou trop volumineux.")
                return
            brut = self.rfile.read(taille)
            donnees = json.loads(brut.decode("utf-8"), parse_constant=lambda x: (_ for _ in ()).throw(ValueError("Nombre non fini interdit")))
            if not isinstance(donnees, dict):
                raise ValueError("Un objet JSON est requis.")
            self._route_post(urlsplit(self.path).path, donnees)
        except (UnicodeError, json.JSONDecodeError, ValueError) as exc:
            self._erreur(400, str(exc)[:200])
        except (BrokenPipeError, ConnectionResetError):
            pass
        except Exception as exc:
            print(f"Erreur interne : {exc!r}", flush=True)
            try:
                self._erreur(500, "Erreur interne ; le message n’a pas été traité.")
            except (BrokenPipeError, ConnectionResetError):
                pass

    def _route_post(self, chemin, d):
        store = self.server.stockage
        if chemin == "/api/chats/new":
            chat = store.nouveau_chat(d.get("name") or "Nouveau chat")
            self._json(200, {"chat": chat})
            return
        if chemin == "/api/import":
            if d.get("confirmation") is not True:
                self._erreur(409, "Confirmation explicite requise.")
                return
            store.importer(d.get("data"))
            self._json(200, {"ok": True})
            return
        cid = d.get("chat_id")
        if chemin == "/api/chat":
            resultat = repondre(store, cid, d.get("message"), d.get("seuil", 0.54))
            self._json(200, resultat)
        elif chemin == "/api/chats/rename":
            store.renommer(cid, d.get("name"))
            self._json(200, {"ok": True})
        elif chemin == "/api/chats/delete":
            if d.get("confirmation") is not True:
                self._erreur(409, "Confirmation explicite requise.")
                return
            store.supprimer_chat(cid)
            self._json(200, {"ok": True})
        elif chemin == "/api/teach":
            exemple, cree = store.apprendre(cid, d.get("question"), d.get("reponse"))
            self._json(200, {"exemple": exemple, "cree": cree})
        elif chemin == "/api/teach/delete":
            store.supprimer_exemple(cid, d.get("example_id"))
            self._json(200, {"ok": True})
        elif chemin == "/api/teach/clear":
            if d.get("confirmation") is not True:
                self._erreur(409, "Confirmation explicite requise.")
                return
            store.vider_exemples(cid)
            self._json(200, {"ok": True})
        else:
            self._erreur(404, "Route inconnue.")

    def log_message(self, format, *args):
        print(f"{self.client_address[0]} — {format % args}", flush=True)


def servir(port=8765, dossier=None):
    dossier = Path(dossier) if dossier else dossier_donnees_defaut()
    if not 0 <= port <= 65535:
        raise ValueError("Le port doit être entre 0 et 65535.")
    serveur = ServeurPetitNuage(("127.0.0.1", port), dossier)
    print(f"Petit Nuage v{__version__} — http://127.0.0.1:{serveur.server_port}", flush=True)
    print(f"Données locales : {serveur.stockage.fichier}", flush=True)
    print("Réseau désactivé. Arrêt : Ctrl+C.", flush=True)
    return serveur
