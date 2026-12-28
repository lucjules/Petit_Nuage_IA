# Petit Nuage — assistant local pour Arch Linux (v3)

Version : 28 décembre 2026. Application locale expérimentale, sans poids préentraînés, corpus livré, dialogues synthétiques ni API IA. Les exemples et textes du modèle sont exclusivement fournis par l’utilisateur.

## Installation rapide

```sh
./verifier_arch.sh
./installer_arch.sh
./lancer_arch.sh
```

Ouvrir `http://127.0.0.1:8765`. Loopback par défaut. Aucun téléchargement de poids.

## Modes et génération

Le mode « réponses apprises » retrouve uniquement les exemples enseignés, isolés par identifiant de chat, et s’abstient sans correspondance adéquate. La démo est déterministe. Le générateur expérimental est un Transformer causal entraîné depuis une initialisation aléatoire et uniquement sur les `.txt` expressément fournis. Sans PyTorch ou checkpoint compatible, le serveur l’indique clairement.

L’entraînement permet de régler profondeur (`--layers`), têtes (`--heads`), dimension (`--dimension`), contexte (`--context`), accumulation (`--grad-accum`), précision mixte (`--mixed-precision auto|off|fp16|bf16`) et tokenizer (`--tokenizer char|bpe|word`). BPE et vocabulaire de mots sont appris sur ces textes; caractère Unicode reste le défaut. Exemple :

```sh
./entrainer.sh ~/textes-autorises 1000 micro
python entrainer.py --data-dir ~/textes-autorises --steps 1000 --preset petit --tokenizer bpe --dimension 96 --heads 4 --layers 3 --context 128 --grad-accum 4 --mixed-precision auto
```

Le script shell d’entraînement demande confirmation des droits; il ne lit que les fichiers `.txt` directs, nettoie une copie temporaire, puis la supprime. Les checkpoints sont locaux, ne pas les partager sans précaution. Le flux SSE transmet les fragments produits immédiatement; en génération expérimentale, l’échantillonnage token par token utilise un cache d’attention borné. La route `/api/chat` reste le repli non-streaming.

## Compétences fermées

Calcul arithmétique via parseur borné (jamais `eval`), conversions étendues (longueur, masse, volume, durée, vitesse et températures), pourcentages, date/arithmetic, calcul horaire sans fuseau, dés avec modificateurs, bases 2/8/10/16, comptage des mots, indices orthographiques, notes et rappels locaux. Aucun shell, sudo, code arbitraire ni conversion monétaire. Les rappels ne déclenchent aucune notification OS.

## Interface

SSE progressif et rendu Markdown échappé, thème sombre/clair/terminal, renommage et suppression des chats, recherche, paramètres de génération température/top-k/top-p, mémoire consultable, import/export JSON des chats et des exemples. Réglages persistés localement dans le navigateur; données serveur en clair.

## Sécurité

Loopback par défaut. LAN facultatif (`PETIT_NUAGE_RESEAU=1`) exige un jeton; HTTP reste non chiffré, réserver au réseau privé de confiance. Les POST sont limités à 16 Ko, 60 requêtes/minute/IP, contrôlés par CSRF et origine/hôte. Les identifiants de chat ont une grammaire stricte; les fichiers de données utilisent écritures atomiques et sauvegardes tournantes. Le contrôle PC reste allowlisté, local, et confirmé explicitement. Le mode téléphone n’expose aucune route PC. Recherche web opt-in et transfert du prompt à DuckDuckGo seulement si explicitement activé.

## Tests et limites

`python -m unittest discover -s tests -v`. Une machine Arch réelle et un entraînement réel doivent être testés avant usage durable. PyTorch est optionnel et n’est pas livré.
