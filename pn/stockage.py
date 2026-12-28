"""Stockage JSON local, borné, atomique et protégé contre les threads concurrents."""
from __future__ import annotations

import copy
import json
import os
import re
import shutil
import tempfile
import threading
import time
import uuid
from pathlib import Path

ID_RE = re.compile(r"^[a-f0-9]{32}$")
MAX_CHATS = 50
MAX_MESSAGES = 300
MAX_EXEMPLES = 500


def _texte(value, limite, champ):
    if not isinstance(value, str):
        raise ValueError(f"{champ} doit être du texte.")
    value = value.strip()
    if not value or len(value) > limite:
        raise ValueError(f"{champ} doit contenir entre 1 et {limite} caractères.")
    return value


class Stockage:
    """Les mutations de ce processus sont sérialisées et les remplacements atomiques."""

    def __init__(self, dossier):
        self.dossier = Path(dossier).expanduser().resolve()
        self.fichier = self.dossier / "petit-nuage.json"
        self.verrou = threading.RLock()
        self.dossier.mkdir(parents=True, exist_ok=True)
        try:
            self.dossier.chmod(0o700)
        except OSError:
            pass
        self.data = self._charger()

    def _charger(self):
        if not self.fichier.exists():
            return {"version": 4, "chats": []}
        try:
            brut = json.loads(self.fichier.read_text(encoding="utf-8"))
            return self.valider(brut)
        except (OSError, UnicodeError, json.JSONDecodeError) as exc:
            raise ValueError(
                f"Sauvegarde illisible : {self.fichier}. Aucun écrasement automatique ; "
                "réparez-la ou restaurez le fichier .bak."
            ) from exc

    @staticmethod
    def valider(brut):
        if not isinstance(brut, dict) or brut.get("version") != 4 or not isinstance(brut.get("chats"), list):
            raise ValueError("Format Petit Nuage v4 invalide.")
        chats = brut["chats"]
        if len(chats) > MAX_CHATS:
            raise ValueError(f"Import limité à {MAX_CHATS} chats.")
        propres, identifiants = [], set()
        for chat in chats:
            if not isinstance(chat, dict):
                raise ValueError("Chat invalide.")
            cid = chat.get("id", "")
            if not isinstance(cid, str) or not ID_RE.fullmatch(cid) or cid in identifiants:
                raise ValueError("Identifiant de chat invalide ou dupliqué.")
            identifiants.add(cid)
            nom = _texte(chat.get("name"), 60, "Nom du chat")
            messages, exemples = chat.get("messages"), chat.get("examples")
            if not isinstance(messages, list) or not isinstance(exemples, list):
                raise ValueError("Messages et exemples doivent être des listes.")
            if len(messages) > MAX_MESSAGES or len(exemples) > MAX_EXEMPLES:
                raise ValueError("Trop de messages ou d'exemples dans un chat.")
            messages_propres = []
            for msg in messages:
                if not isinstance(msg, dict) or msg.get("role") not in ("user", "assistant"):
                    raise ValueError("Message invalide.")
                item = {
                    "role": msg["role"],
                    "texte": _texte(msg.get("texte"), 5000, "Message"),
                    "origine": str(msg.get("origine", ""))[:120],
                    "date": int(msg.get("date", 0)),
                }
                if msg.get("similarite") is not None:
                    similarite = float(msg["similarite"])
                    if not 0 <= similarite <= 1:
                        raise ValueError("Similarité invalide.")
                    item["similarite"] = similarite
                messages_propres.append(item)
            exemples_propres, ids_exemples = [], set()
            for ex in exemples:
                if not isinstance(ex, dict):
                    raise ValueError("Exemple invalide.")
                eid = ex.get("id", "")
                if not isinstance(eid, str) or not ID_RE.fullmatch(eid) or eid in ids_exemples:
                    raise ValueError("Identifiant d'exemple invalide.")
                ids_exemples.add(eid)
                exemples_propres.append({
                    "id": eid,
                    "question": _texte(ex.get("question"), 500, "Question"),
                    "reponse": _texte(ex.get("reponse"), 2000, "Réponse"),
                    "date": int(ex.get("date", 0)),
                })
            propres.append({
                "id": cid, "name": nom, "created": int(chat.get("created", 0)),
                "messages": messages_propres, "examples": exemples_propres,
            })
        return {"version": 4, "chats": propres}

    def _sauver(self):
        self.dossier.mkdir(parents=True, exist_ok=True)
        # Copie de secours sans déplacer l'original : une erreur d'écriture laisse
        # toujours l'ancien fichier principal en place jusqu'au os.replace final.
        if self.fichier.exists():
            try:
                shutil.copy2(self.fichier, self.fichier.with_suffix(".json.bak"))
            except OSError:
                pass
        fd, tmp = tempfile.mkstemp(prefix="petit-nuage-", suffix=".tmp", dir=self.dossier)
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as flux:
                json.dump(self.data, flux, ensure_ascii=False, indent=2, allow_nan=False)
                flux.flush()
                os.fsync(flux.fileno())
            os.chmod(tmp, 0o600)
            os.replace(tmp, self.fichier)
        finally:
            try:
                os.unlink(tmp)
            except FileNotFoundError:
                pass

    def chats(self):
        with self.verrou:
            return copy.deepcopy(self.data["chats"])

    def chat(self, cid):
        with self.verrou:
            return copy.deepcopy(self._trouver(cid))

    def nouveau_chat(self, nom="Nouveau chat"):
        nom = _texte(nom, 60, "Nom du chat")
        with self.verrou:
            if len(self.data["chats"]) >= MAX_CHATS:
                raise ValueError(f"Limite de {MAX_CHATS} chats atteinte.")
            chat = {"id": uuid.uuid4().hex, "name": nom, "created": int(time.time()),
                    "messages": [], "examples": []}
            self.data["chats"].insert(0, chat)
            self._sauver()
            return copy.deepcopy(chat)

    def renommer(self, cid, nom):
        nom = _texte(nom, 60, "Nom du chat")
        with self.verrou:
            self._trouver(cid)["name"] = nom
            self._sauver()

    def supprimer_chat(self, cid):
        with self.verrou:
            self._trouver(cid)
            self.data["chats"] = [c for c in self.data["chats"] if c["id"] != cid]
            self._sauver()

    def _trouver(self, cid):
        if not isinstance(cid, str) or not ID_RE.fullmatch(cid):
            raise ValueError("Identifiant de chat invalide.")
        for chat in self.data["chats"]:
            if chat["id"] == cid:
                return chat
        raise ValueError("Chat introuvable.")

    def trouver_par_nom_ou_id(self, reference):
        if not isinstance(reference, str):
            return None
        with self.verrou:
            for chat in self.data["chats"]:
                if chat["id"] == reference or chat["name"].casefold() == reference.casefold():
                    return copy.deepcopy(chat)
        return None

    def ajouter_echange(self, cid, question, reponse, origine, similarite=None):
        question = _texte(question, 1000, "Message")
        reponse = _texte(reponse, 5000, "Réponse")
        with self.verrou:
            chat = self._trouver(cid)
            maintenant = int(time.time())
            assistant = {"role": "assistant", "texte": reponse, "origine": origine[:120],
                         "similarite": similarite, "date": maintenant}
            chat["messages"].extend([
                {"role": "user", "texte": question, "origine": "", "date": maintenant}, assistant,
            ])
            chat["messages"] = chat["messages"][-MAX_MESSAGES:]
            self._sauver()

    def apprendre(self, cid, question, reponse):
        question = _texte(question, 500, "Question")
        reponse = _texte(reponse, 2000, "Réponse")
        with self.verrou:
            chat = self._trouver(cid)
            for exemple in chat["examples"]:
                if exemple["question"].casefold() == question.casefold():
                    exemple["reponse"] = reponse
                    exemple["date"] = int(time.time())
                    self._sauver()
                    return copy.deepcopy(exemple), False
            if len(chat["examples"]) >= MAX_EXEMPLES:
                raise ValueError(f"Limite de {MAX_EXEMPLES} exemples par chat atteinte.")
            exemple = {"id": uuid.uuid4().hex, "question": question,
                       "reponse": reponse, "date": int(time.time())}
            chat["examples"].append(exemple)
            self._sauver()
            return copy.deepcopy(exemple), True

    def supprimer_exemple(self, cid, eid):
        with self.verrou:
            chat = self._trouver(cid)
            avant = len(chat["examples"])
            chat["examples"] = [e for e in chat["examples"] if e["id"] != eid]
            if len(chat["examples"]) == avant:
                raise ValueError("Exemple introuvable.")
            self._sauver()

    def vider_exemples(self, cid):
        with self.verrou:
            self._trouver(cid)["examples"] = []
            self._sauver()

    def importer(self, brut):
        nouvelles = self.valider(brut)
        with self.verrou:
            self.data = nouvelles
            self._sauver()
