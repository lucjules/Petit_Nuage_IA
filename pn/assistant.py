"""Logique partagée par le serveur HTTP et le chat terminal."""
from __future__ import annotations

from .apprentissage import MoteurApprentissage
from .competences import traiter

MOTEUR = MoteurApprentissage()


def repondre(stockage, chat_id, message, seuil=0.54):
    if not isinstance(message, str) or not message.strip() or len(message.strip()) > 1000:
        raise ValueError("Le message doit contenir entre 1 et 1000 caractères.")
    message = message.strip()
    try:
        seuil = max(0.40, min(0.85, float(seuil)))
    except (TypeError, ValueError, OverflowError):
        seuil = 0.54

    competence = traiter(message)
    if competence is not None:
        resultat = {"reponse": competence, "origine": "compétence locale déterministe",
                    "similarite": None, "accepte": True, "suggestions": []}
    else:
        chat = stockage.chat(chat_id)
        decision = MOTEUR.repondre(chat["examples"], message, seuil)
        if decision["accepte"]:
            texte = decision["reponse"]
            origine = f"réponse apprise dans ce chat · similarité {decision['similarite']:.2f}"
        else:
            texte = "Je n’ai pas d’exemple assez proche pour répondre sans risquer d’inventer. Tu peux m’apprendre la réponse."
            if decision["raison"] == "ambigu":
                texte = "Plusieurs réponses apprises sont trop proches pour choisir sans me tromper. Precise la question ou corrige mes exemples."
            origine = "abstention · aucune réponse apprise suffisamment fiable"
        resultat = {"reponse": texte, "origine": origine,
                    "similarite": decision.get("similarite"), "accepte": decision["accepte"],
                    "raison": decision["raison"], "suggestions": decision["suggestions"]}
    stockage.ajouter_echange(chat_id, message, resultat["reponse"], resultat["origine"], resultat["similarite"])
    return resultat
