"""Recherche locale de réponses apprises, avec similarité explicite et abstention.

Aucun réseau, aucun poids préentraîné et aucune affirmation de comprendre le sens.
Le score est une similarité lexicale, pas une probabilité que la réponse soit vraie.
"""
from __future__ import annotations

import math
import re
import unicodedata
from collections import Counter
from difflib import SequenceMatcher

MOT_RE = re.compile(r"[^\W\d_]+|\d+(?:[.,]\d+)?", re.UNICODE)
MOTS_VIDES = set("""a au aux avec ce ces dans de des du elle en et eux il ils je la le les leur lui ma mais me meme mes moi mon ne nos notre nous on ou par pas pour qu que qui sa se ses son sur ta te tes toi ton tu un une vos votre vous c d j l m n s t y etre avoir faire""".split())
NEGATIONS = {"ne", "pas", "jamais", "aucun", "aucune", "sans", "non", "plus", "moins"}
GENERIQUES = set("""quelle quel quels quelles comment pourquoi quand combien ou est sont etre faire peut peux pourrais voudrais donner donne trouve trouver cherche recherche savoir preciser precision""".split())
EQUIVALENCES = {
    "docteur": "medecin", "doc": "medecin", "medecin": "medecin",
    "auto": "voiture", "automobile": "voiture", "voiture": "voiture",
    "ordinateur": "pc", "pc": "pc", "portable": "pc",
    "mobile": "telephone", "telephone": "telephone",
    "appart": "appartement", "appartement": "appartement",
}


def normaliser(texte):
    texte = unicodedata.normalize("NFKD", str(texte).casefold().replace("œ", "oe").replace("æ", "ae"))
    texte = "".join(c for c in texte if not unicodedata.combining(c))
    return " ".join(MOT_RE.findall(texte.replace("’", " ").replace("'", " ")))


def jetons(texte, garder_mots_vides=False):
    brut = normaliser(texte).split()
    return [EQUIVALENCES.get(t, t) for t in brut if garder_mots_vides or t not in MOTS_VIDES]


def _cosinus(a, b):
    if not a or not b:
        return 0.0
    if len(a) > len(b):
        a, b = b, a
    numerateur = sum(v * b.get(k, 0.0) for k, v in a.items())
    na = math.sqrt(sum(v * v for v in a.values()))
    nb = math.sqrt(sum(v * v for v in b.values()))
    return numerateur / (na * nb) if na and nb else 0.0


def _ngrammes(texte, n=(3, 4, 5)):
    texte = " ".join(normaliser(texte).split())
    return Counter(texte[i:i+taille] for taille in n for i in range(max(0, len(texte)-taille+1)))


def _similarite_token(a, b):
    if a == b:
        return 1.0
    if min(len(a), len(b)) < 4:
        return 0.0
    return SequenceMatcher(None, a, b).ratio()


class MoteurApprentissage:
    """Combine TF-IDF, n-grammes, couverture et garde-fous de contradiction."""

    def classer(self, exemples, question, limite=5):
        docs = [e for e in exemples if isinstance(e, dict) and e.get("question") and e.get("reponse")]
        if not docs or not normaliser(question):
            return []
        qnorm = normaliser(question)
        qtokens = jetons(question) or jetons(question, True)
        qnums = set(re.findall(r"\d+(?:[.,]\d+)?", qnorm))
        qneg = bool(NEGATIONS.intersection(qnorm.split()))
        token_docs = [jetons(d["question"]) or jetons(d["question"], True) for d in docs]
        df = Counter(t for tokens in token_docs for t in set(tokens))
        n = len(docs)

        def idf(t):
            return math.log((1+n)/(1+df.get(t, 0))) + 1

        def vecteur(tokens):
            comptes = Counter(tokens)
            return {t: (1+math.log(c))*idf(t) for t, c in comptes.items()}

        qv, qchar = vecteur(qtokens), _ngrammes(question)
        total_idf = sum(idf(t) for t in set(qtokens)) or 1.0
        resultats = []
        for doc, tokens in zip(docs, token_docs):
            dnorm = normaliser(doc["question"])
            lexical = couverture = 0.0
            if qnorm == dnorm:
                score, lexical, couverture = 1.0, 1.0, 1.0
            else:
                lexical = _cosinus(qv, vecteur(tokens))
                caracteres = _cosinus(qchar, _ngrammes(doc["question"]))
                ensemble = set(tokens)
                exacte = sum(idf(t) for t in ensemble.intersection(qtokens))
                souple, inconnus = 0.0, []
                for t in set(qtokens):
                    meilleur = max((_similarite_token(t, d) for d in ensemble), default=0.0)
                    partiel = 0.5*max(0.0, (meilleur-0.72)/0.28) if meilleur >= 0.72 else 0.0
                    souple += idf(t)*(1.0 if meilleur == 1.0 else partiel)
                    if meilleur < 0.72 and t not in GENERIQUES and len(t) >= 3:
                        inconnus.append(t)
                couverture = min(1.0, max(exacte, souple)/total_idf)
                sequence = SequenceMatcher(None, qnorm, dnorm).ratio()
                score = 0.56*lexical + 0.20*caracteres + 0.16*couverture + 0.08*sequence
                # Un nom, une entité ou un concept inconnu ne doit pas être noyé dans
                # une question par ailleurs identique (« France » contre « Italie »).
                if inconnus:
                    score = min(score, 0.49)
                    couverture = min(couverture, 0.49)
                if qnums != set(re.findall(r"\d+(?:[.,]\d+)?", dnorm)):
                    score = min(score*0.45, 0.45)
                if qneg != bool(NEGATIONS.intersection(dnorm.split())):
                    score = min(score*0.35, 0.35)
            resultats.append({"id": doc.get("id", ""), "question": doc["question"],
                              "reponse": doc["reponse"], "score": round(min(1.0, score), 4),
                              "lexical": round(lexical, 4), "couverture": round(couverture, 4)})
        return sorted(resultats, key=lambda r: r["score"], reverse=True)[:max(1, min(20, limite))]

    def repondre(self, exemples, question, seuil=0.54):
        classes = self.classer(exemples, question, limite=5)
        if not classes:
            return {"accepte": False, "raison": "aucun_exemple", "suggestions": []}
        meilleur = classes[0]
        assez_proche = meilleur["score"] >= seuil and meilleur["couverture"] >= 0.45
        if normaliser(question) == normaliser(meilleur["question"]):
            assez_proche = True
        ambigu = False
        for autre in classes[1:]:
            meme_question = normaliser(autre["question"]) == normaliser(meilleur["question"])
            reponse_differente = normaliser(autre["reponse"]) != normaliser(meilleur["reponse"])
            if reponse_differente and (meme_question or (autre["score"] >= meilleur["score"]-0.035 and meilleur["score"] < 0.82)):
                ambigu = True
                break
        accepte = assez_proche and not ambigu
        return {
            "accepte": accepte,
            "raison": "ambigu" if ambigu else ("trop_different" if not assez_proche else "ok"),
            "reponse": meilleur["reponse"] if accepte else None,
            "question_source": meilleur["question"] if accepte else None,
            "similarite": meilleur["score"],
            "suggestions": [{"question": r["question"], "score": r["score"]} for r in classes[:3]],
        }
