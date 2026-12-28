"""Petites compétences déterministes ; aucune évaluation de code arbitraire."""
from __future__ import annotations

import ast
import datetime as dt
import operator
import random
import re
import zoneinfo

OPS = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul,
       ast.Div: operator.truediv, ast.Mod: operator.mod, ast.Pow: operator.pow,
       ast.USub: operator.neg, ast.UAdd: operator.pos}
UNITES = {
    "mm": ("longueur", .001), "cm": ("longueur", .01), "m": ("longueur", 1),
    "km": ("longueur", 1000), "mi": ("longueur", 1609.344), "ft": ("longueur", .3048),
    "g": ("masse", .001), "kg": ("masse", 1), "t": ("masse", 1000),
    "lb": ("masse", .45359237), "oz": ("masse", .028349523125),
    "ml": ("volume", .001), "cl": ("volume", .01), "l": ("volume", 1),
    "s": ("temps", 1), "min": ("temps", 60), "h": ("temps", 3600),
    "km/h": ("vitesse", 1), "mph": ("vitesse", 1.609344), "m/s": ("vitesse", 3.6),
}


def calculer(expression):
    if len(expression) > 120:
        raise ValueError("Calcul trop long.")
    arbre = ast.parse(expression, mode="eval")
    if sum(1 for _ in ast.walk(arbre)) > 50:
        raise ValueError("Calcul trop complexe.")

    def evaluer(noeud, profondeur=0):
        if profondeur > 16:
            raise ValueError("Imbrication trop importante.")
        if isinstance(noeud, ast.Expression):
            return evaluer(noeud.body, profondeur+1)
        if isinstance(noeud, ast.Constant) and type(noeud.value) in (int, float):
            if abs(noeud.value) > 1e12:
                raise ValueError("Nombre trop grand.")
            return noeud.value
        if isinstance(noeud, ast.UnaryOp) and type(noeud.op) in (ast.USub, ast.UAdd):
            return OPS[type(noeud.op)](evaluer(noeud.operand, profondeur+1))
        if isinstance(noeud, ast.BinOp) and type(noeud.op) in OPS:
            gauche, droite = evaluer(noeud.left, profondeur+1), evaluer(noeud.right, profondeur+1)
            if isinstance(noeud.op, ast.Pow) and (not isinstance(droite, int) or not 0 <= droite <= 16 or abs(gauche) > 1e6):
                raise ValueError("Puissance limitée à un exposant entier de 0 à 16.")
            resultat = OPS[type(noeud.op)](gauche, droite)
            if isinstance(resultat, int) and resultat.bit_length() > 256:
                raise ValueError("Résultat entier trop grand.")
            if isinstance(resultat, float) and abs(resultat) > 1e100:
                raise ValueError("Résultat trop grand.")
            return resultat
        raise ValueError("Seules les opérations arithmétiques simples sont autorisées.")

    try:
        return evaluer(arbre)
    except (SyntaxError, ZeroDivisionError, OverflowError, ValueError) as exc:
        if isinstance(exc, ValueError) and str(exc) in {"Calcul trop complexe.", "Imbrication trop importante.", "Nombre trop grand.", "Puissance limitée à un exposant entier de 0 à 16.", "Résultat entier trop grand.", "Résultat trop grand.", "Seules les opérations arithmétiques simples sont autorisées."}:
            raise
        raise ValueError("Expression arithmétique invalide.") from exc


def convertir(valeur, source, destination):
    source, destination = source.casefold().replace("°", ""), destination.casefold().replace("°", "")
    if source in ("c", "f", "k") or destination in ("c", "f", "k"):
        if source not in ("c", "f", "k") or destination not in ("c", "f", "k"):
            raise ValueError("Température incompatible avec cette unité.")
        celsius = valeur if source == "c" else (valeur-32)*5/9 if source == "f" else valeur-273.15
        if celsius < -273.15:
            raise ValueError("Température inférieure au zéro absolu.")
        return celsius if destination == "c" else celsius*9/5+32 if destination == "f" else celsius+273.15
    if source not in UNITES or destination not in UNITES or UNITES[source][0] != UNITES[destination][0]:
        raise ValueError("Unités inconnues ou incompatibles.")
    return valeur*UNITES[source][1]/UNITES[destination][1]


def _nombre(texte):
    return float(texte.replace(",", "."))


def traiter(message):
    """Retourne une réponse, ou None si le message n'est pas une commande reconnue."""
    brut = message.strip()
    low = brut.casefold()
    if low in ("aide", "aide-moi", "que peux-tu faire", "que peux tu faire"):
        return ("Commandes locales : « calcule (2+3)*4 », « convertis 32 °f en °c », "
                "« pourcentage 25% de 80 », « combien de mots dans … », « date dans 3 jours », "
                "« heure Europe/Paris », « lance 2d6+3 ». Pour le reste, enseigne-moi une réponse.")
    if re.match(r"^(calcule|combien font)\b", low):
        expression = re.sub(r"^(calcule|combien font)\s*", "", brut, flags=re.I).rstrip(" ?")
        return f"Résultat : {calculer(expression):g}."
    mt = re.fullmatch(r"convertis\s+(-?\d+(?:[.,]\d+)?)\s*([a-zà-ÿ/°]+)\s+(?:en|vers)\s+([a-zà-ÿ/°]+)", low)
    if mt:
        return f"Résultat : {convertir(_nombre(mt.group(1)), mt.group(2), mt.group(3)):g} {mt.group(3)}."
    mt = re.fullmatch(r"pourcentage\s+(\d+(?:[.,]\d+)?)\s*%\s*(?:de|sur)\s*(-?\d+(?:[.,]\d+)?)", low)
    if mt:
        return f"Résultat : {_nombre(mt.group(1))*_nombre(mt.group(2))/100:g}."
    mt = re.fullmatch(r"(?:date\s+)?dans\s+(\d{1,5})\s+(jours?|semaines?)", low)
    if mt:
        jours = int(mt.group(1))*(7 if mt.group(2).startswith("semaine") else 1)
        if jours > 36500:
            raise ValueError("Limite : 36 500 jours.")
        return "Date : "+(dt.date.today()+dt.timedelta(days=jours)).isoformat()+"."
    mt = re.fullmatch(r"heure\s+([\w/+-]+)", brut, re.I)
    if mt:
        try:
            maintenant = dt.datetime.now(zoneinfo.ZoneInfo(mt.group(1)))
        except (zoneinfo.ZoneInfoNotFoundError, ValueError) as exc:
            raise ValueError("Fuseau horaire IANA inconnu.") from exc
        return f"Heure {mt.group(1)} : {maintenant:%Y-%m-%d %H:%M %Z}."
    if low in ("quelle heure est-il", "quelle heure", "heure actuelle"):
        return "Heure locale : "+dt.datetime.now().astimezone().strftime("%H:%M %Z")+"."
    mt = re.fullmatch(r"(?:lance\s+)?(\d{0,2})d(\d{1,3})(?:\s*([+-])\s*(\d{1,4}))?", low)
    if mt:
        nombre, faces = int(mt.group(1) or 1), int(mt.group(2))
        if not 1 <= nombre <= 100 or not 2 <= faces <= 1000:
            raise ValueError("Dés limites : 1 à 100 dés, 2 à 1000 faces.")
        modificateur = int(mt.group(4) or 0)*(-1 if mt.group(3) == "-" else 1)
        lancers = [random.SystemRandom().randint(1, faces) for _ in range(nombre)]
        return f"Lancers : {', '.join(map(str, lancers))} ; total : {sum(lancers)+modificateur}."
    if re.match(r"^(combien de mots|compte les mots|nombre de mots)\b", low):
        texte = re.sub(r"^.*?\bdans\s+", "", brut, flags=re.I).rstrip(" ?!.")
        return f"Nombre de mots : {len(re.findall(r'[^\W_]+(?:[’\'][^\W_]+)?', texte, re.UNICODE))}."
    return None
